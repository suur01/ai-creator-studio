"""Read-only checkpoint check: python -B stage3b/test_candidates.py CACHE_DIR."""
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / 'stage3b/package-candidates.json').read_text())
assert manifest['status'] == 'CANDIDATES_NOT_APPROVED_FOR_INSTALLATION'
requirements = dict(line.split('==') for line in (ROOT / 'requirements.txt').read_text().splitlines())
for platform in manifest['platforms']:
    wheels = [w for w in manifest['wheels'] if w['platform'] in ('any', platform)]
    assert len(wheels) == len(requirements)
    assert {w['name']: w['version'] for w in wheels} == requirements
    assert len([p for p in manifest['packages'] if p['platform'] == platform]) == 3

entries = manifest['packages'] + manifest['wheels']
assert len({p['filename'] for p in entries}) == len(entries)
cache = Path(sys.argv[1])
failures = []
for entry in entries:
    name = entry['filename']
    assert Path(name).name == name and '\\' not in name
    url = urlsplit(entry['url'])
    assert url.scheme == 'https' and url.hostname in manifest['allowed_download_hosts']
    assert not url.username and not url.password
    assert re.fullmatch(r'[0-9a-f]{64}', entry['sha256']) and entry['size'] > 0
    path = cache / name
    if path.is_symlink() or not path.is_file() or path.stat().st_size != entry['size']:
        failures.append(name)
        print('FAIL missing or wrong size:', name)
        continue
    with path.open('rb') as file:
        valid = hashlib.file_digest(file, 'sha256').hexdigest() == entry['sha256']
    if not valid:
        failures.append(name)
    print('PASS' if valid else 'FAIL hash:', name)

assert not failures, failures
print('All candidate package bytes verified; this does not establish runtime readiness.')