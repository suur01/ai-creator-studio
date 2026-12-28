"""Local negative checks; only writes inside a newly created test directory."""
import errno
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
from unittest.mock import patch

import setup_linux as setup


def rejected(fn, exceptions=(setup.Blocked, tarfile.TarError)):
    try:
        fn()
    except exceptions:
        return
    raise AssertionError('Expected rejection')


def main():
    root = Path(tempfile.mkdtemp(prefix='stage3b-negative-'))
    print('Test fixtures:', root, flush=True)
    source = root / 'source'
    cache = root / 'cache'
    source.mkdir()
    cache.mkdir()
    package = {'filename': 'test.whl', 'size': 4, 'sha256': hashlib.sha256(b'good').hexdigest()}
    file = source / package['filename']
    assert setup.cache_entries(source, [package])[0]['status'] == 'MISSING_OR_CORRUPT'
    file.write_bytes(b'evil')
    rejected(lambda: setup.import_cache(source, cache, [package]))
    file.write_bytes(b'good')
    target = cache / package['sha256'] / package['filename']
    # Simulate a short write/disk-full while publishing the private cache copy.
    with patch.object(setup.os, 'fsync', side_effect=OSError(errno.ENOSPC, 'disk full')):
        rejected(lambda: setup.import_cache(source, cache, [package]), (OSError,))
    assert not target.exists() and list(target.parent.glob('*.part'))
    setup.import_cache(source, cache, [package])
    assert setup.valid(target, package) and file.read_bytes() == b'good'
    assert setup.cache_entries(None, [package], cache)[0]['status'] == 'PASS'
    print('PASS missing/corrupt cache, interrupted copy, recovery and source preservation')

    for index, (name, kind, link) in enumerate([
        ('../escape', tarfile.REGTYPE, ''), ('/escape', tarfile.REGTYPE, ''),
        ('top/../../escape', tarfile.REGTYPE, ''), ('top/link', tarfile.SYMTYPE, '../../escape'),
        ('top/link', tarfile.SYMTYPE, '/escape'), ('top/device', tarfile.CHRTYPE, ''),
        ('top/hard', tarfile.LNKTYPE, 'top/file'), ('top/C:\\escape', tarfile.REGTYPE, ''),
    ]):
        archive = root / f'bad-{index}.tar'
        destination = root / f'out-{index}'
        destination.mkdir()
        with tarfile.open(archive, 'w') as tar:
            member = tarfile.TarInfo(name)
            member.type, member.linkname = kind, link
            tar.addfile(member)
        rejected(lambda: setup.extract(archive, destination, 'top'))
    archive = root / 'link-ancestor.tar'
    destination = root / 'link-out'
    destination.mkdir()
    with tarfile.open(archive, 'w') as tar:
        member = tarfile.TarInfo('top/link')
        member.type, member.linkname = tarfile.SYMTYPE, 'other'
        tar.addfile(member)
        member = tarfile.TarInfo('top/link/file')
        member.size = 4
        tar.addfile(member, io.BytesIO(b'evil'))
    rejected(lambda: setup.extract(archive, destination, 'top'))
    assert not (root / 'escape').exists() and not (destination / 'top/other/file').exists()
    print('PASS traversal, absolute path, special file, escaping links and link ancestors')

    workspace = root / 'workspace'
    setup.workspace(workspace, True)
    with setup.locked(workspace):
        rejected(lambda: lock_once(workspace))
    lock_once(workspace)
    with patch.object(setup.shutil, 'disk_usage', return_value=setup.shutil._ntuple_diskusage(100, 99, 1)):
        rejected(lambda: setup.require_space(workspace))
    rejected(lambda: setup.workspace(setup.ROOT.parent / 'data', True))
    assert 'STUDIO_DATA' not in setup.environment(root) and 'PYTHONPATH' not in setup.environment(root)
    print('PASS exclusive lock, disk reserve, protected location and restricted child environment')
    candidate = workspace / 'runtime' / 'candidate'
    runtime = candidate / 'files'
    runtime.mkdir(parents=True)
    executable = runtime / 'example'
    executable.write_bytes(b'original')
    (candidate / 'receipt.json').write_text(json.dumps({
        'manifest_sha256': setup.MANIFEST_SHA, 'inventory': setup.inventory(runtime)}))
    assert setup.reusable(workspace) == candidate
    executable.write_bytes(b'corrupt!')
    assert setup.reusable(workspace) is None and executable.read_bytes() == b'corrupt!'
    (candidate / 'receipt.json').write_text('{broken')
    assert setup.reusable(workspace) is None
    print('PASS runtime integrity, corrupted receipt and preservation of failed candidate')
    print('ALL SETUP NEGATIVE CHECKS PASSED')


def lock_once(root):
    with setup.locked(root):
        pass


if __name__ == '__main__':
    main()