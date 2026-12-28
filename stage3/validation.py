"""Bounded content validation. Model files are never opened by Blender."""
import base64
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

MIB = 1024 ** 2
FORMATS = {
    'png': ('image', 'image/png', 20), 'jpg': ('image', 'image/jpeg', 20),
    'jpeg': ('image', 'image/jpeg', 20), 'webp': ('image', 'image/webp', 20),
    'wav': ('audio', 'audio/wav', 100), 'mp3': ('audio', 'audio/mpeg', 100),
    'blend': ('model', 'application/octet-stream', 250),
    'glb': ('model', 'model/gltf-binary', 250), 'gltf': ('model', 'model/gltf+json', 50),
}


class Invalid(ValueError):
    pass


def require(condition):
    if not condition:
        raise Invalid('Konten file rusak atau tidak didukung')


def bounded(args, timeout):
    # Limit output on disk as well as decoder memory/CPU; no user-supplied switches.
    with tempfile.TemporaryFile() as output:
        subprocess.run(['prlimit', '--as=1073741824', f'--cpu={timeout}',
                        '--fsize=4194304', '--', *args], stdout=output,
                       stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                       timeout=timeout, check=True)
        output.seek(0)
        return output.read(4 * MIB)


def signature(path, fmt):
    with path.open('rb') as file:
        head = file.read(16)
        if fmt == 'png':
            return head.startswith(b'\x89PNG\r\n\x1a\n')
        if fmt in ('jpg', 'jpeg'):
            return head.startswith(b'\xff\xd8\xff')
        if fmt == 'webp':
            return head[:4] == b'RIFF' and head[8:12] == b'WEBP'
        if fmt == 'wav':
            return head[:4] == b'RIFF' and head[8:12] == b'WAVE'
        if fmt == 'mp3':
            return head.startswith(b'ID3') or (len(head) >= 2 and head[0] == 255 and head[1] & 224 == 224)
        if fmt == 'blend':
            return head.startswith(b'BLENDER')
        if fmt == 'glb':
            return head.startswith(b'glTF')
        return True  # JSON is parsed, not identified by a weak magic byte.


def image_structure(path, fmt):
    size = path.stat().st_size
    with path.open('rb') as file:
        if fmt in ('jpg', 'jpeg'):
            file.seek(-2, 2)
            require(file.read() == b'\xff\xd9')
        elif fmt == 'png':
            file.seek(8)
            while file.tell() < size:
                length, kind = struct.unpack('>I4s', file.read(8))
                require(kind not in (b'acTL', b'fcTL', b'fdAT') and file.tell() + length + 4 <= size)
                crc = zlib.crc32(kind)
                remaining = length
                while remaining:
                    chunk = file.read(min(MIB, remaining))
                    require(bool(chunk))
                    crc = zlib.crc32(chunk, crc)
                    remaining -= len(chunk)
                require(crc == struct.unpack('>I', file.read(4))[0])
                if kind == b'IEND':
                    require(length == 0 and file.tell() == size)
                    return
            require(False)
        else:
            file.seek(4)
            require(struct.unpack('<I', file.read(4))[0] + 8 == size)
            file.seek(12)
            while file.tell() < size:
                kind, length = struct.unpack('<4sI', file.read(8))
                require(kind not in (b'ANIM', b'ANMF') and file.tell() + length + length % 2 <= size)
                if kind == b'VP8X':
                    require(length == 10 and not (file.read(1)[0] & 2))
                    file.seek(-1, 1)
                file.seek(length + length % 2, 1)


def media(path, fmt, preview):
    demux, codec = {'png': ('png_pipe', 'png'), 'jpg': ('jpeg_pipe', 'mjpeg'),
                    'jpeg': ('jpeg_pipe', 'mjpeg'), 'webp': ('webp_pipe', 'webp'),
                    'wav': ('wav', None), 'mp3': ('mp3', 'mp3')}[fmt]
    source = ['-protocol_whitelist', 'file', '-threads', '2', '-f', demux, '-i', str(path)]
    info = json.loads(bounded(['ffprobe', '-v', 'error', *source, '-show_entries',
                              'stream=codec_name,codec_type,width,height,sample_rate,channels:format=duration',
                              '-of', 'json'], 10))
    streams = info['streams']
    require(len(streams) == 1)
    stream = streams[0]
    require(stream['codec_name'] == codec if codec else stream['codec_name'] in {
        'pcm_u8', 'pcm_s16le', 'pcm_s24le', 'pcm_s32le', 'pcm_s64le', 'pcm_f32le', 'pcm_f64le'})
    image = FORMATS[fmt][0] == 'image'
    if image:
        w, h = stream['width'], stream['height']
        require(stream['codec_type'] == 'video' and 0 < w <= 8192 and 0 < h <= 8192 and w*h <= 32_000_000)
        image_structure(path, fmt)
    else:
        duration = float(info['format']['duration'])
        require(stream['codec_type'] == 'audio' and 0 < duration <= 1800 and math.isfinite(duration)
                and 1 <= stream['channels'] <= 2 and 8000 <= int(stream['sample_rate']) <= 96000)
        if fmt == 'wav':
            with path.open('rb') as file:
                file.seek(4)
                require(struct.unpack('<I', file.read(4))[0] + 8 == path.stat().st_size)
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-err_detect', 'explode',
               '-filter_threads', '2', *source, '-map', '0:0', '-threads', '2']
    progress = bounded([*command, '-progress', 'pipe:1', '-f', 'null', '-'], 60)
    values = dict(line.split('=', 1) for line in progress.decode().splitlines() if '=' in line)
    require(values.get('progress') == 'end')
    if image:
        require(int(values['frame']) == 1)
        bounded([*command, '-frames:v', '1', '-vf', "scale=w='min(512,iw)':h='min(512,ih)':force_original_aspect_ratio=decrease",
                 '-map_metadata', '-1', '-update', '1', '-n', str(preview)], 20)
        require(preview.is_file() and 0 < preview.stat().st_size <= 4*MIB)
    else:
        require(0 < int(values['out_time_us']) <= 1800 * 1_000_000)


def blend(path):
    size = path.stat().st_size
    with path.open('rb') as file:
        head = file.read(12)
        require(len(head) == 12 and head[:7] == b'BLENDER' and head[7:8] in (b'-', b'_')
                and head[8:9] in (b'v', b'V') and head[9:] == b'405')
        endian = '<' if head[8:9] == b'v' else '>'
        header = struct.Struct(endian + ('4siQii' if head[7:8] == b'-' else '4siIii'))
        blocks = 0
        while file.tell() < size:
            code, length, _, _, _ = header.unpack(file.read(header.size))
            require(0 <= length <= size-file.tell())
            file.seek(length, 1)
            if code == b'ENDB':
                require(length == 0 and file.tell() == size and blocks > 0)
                return
            blocks += 1
        require(False)


def object_pairs(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def integer(value):
    require(type(value) is int and value >= 0)
    return value


def embedded(uri, types):
    require(isinstance(uri, str))
    header, sep, content = uri.partition(',')
    require(sep and header in {f'data:{mime};base64' for mime in types})
    return base64.b64decode(content, validate=True)


def gltf(path, fmt):
    binary = None
    binary_offset = 0
    with path.open('rb') as file:
        if fmt == 'glb':
            magic, version, length = struct.unpack('<4sII', file.read(12))
            require(magic == b'glTF' and version == 2 and length == path.stat().st_size)
            n, kind = struct.unpack('<I4s', file.read(8))
            require(kind == b'JSON' and 0 < n <= 8*MIB and n % 4 == 0 and n <= length-20)
            raw = file.read(n)
            if file.tell() < length:
                n, kind = struct.unpack('<I4s', file.read(8))
                require(kind == b'BIN\0' and n % 4 == 0 and file.tell()+n == length)
                binary = n
                binary_offset = file.tell()
        else:
            raw = file.read(50*MIB+1)
            require(len(raw) <= 50*MIB)
    # Scan nesting before allocating JSON objects; quoted brackets are ignored.
    depth = 0
    quoted = escaped = False
    for byte in raw:
        if quoted:
            if escaped:
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                quoted = False
        elif byte == 34:
            quoted = True
        elif byte in (91, 123):
            depth += 1
            require(depth <= 65)
        elif byte in (93, 125):
            depth -= 1
    doc = json.loads(raw.decode('utf-8'), object_pairs_hook=object_pairs,
                     parse_constant=lambda _: require(False))
    require(isinstance(doc, dict) and isinstance(doc.get('asset'), dict) and doc['asset']['version'] == '2.0')
    require(not doc.get('extensionsUsed') and not doc.get('extensionsRequired'))
    buffers, views, images = (doc.get(key, []) for key in ('buffers', 'bufferViews', 'images'))
    require(all(isinstance(items, list) for items in (buffers, views, images)))
    require(all(isinstance(item, dict) for items in (buffers, views, images) for item in items))
    # Only standard buffer/image URI fields may contain references. No extension execution.
    allowed = {id(item) for item in buffers+images if isinstance(item, dict)}
    count = 0
    def walk(value, depth=0):
        nonlocal count
        count += 1
        require(depth <= 64 and count <= 1_000_000)
        if isinstance(value, dict):
            require(not value.get('extensions'))
            for key, child in value.items():
                if key == 'uri':
                    require(id(value) in allowed and isinstance(child, str) and child.startswith('data:'))
                walk(child, depth+1)
        elif isinstance(value, list):
            for child in value:
                walk(child, depth+1)
        elif isinstance(value, float):
            require(math.isfinite(value))
    walk(doc)
    lengths = []
    for i, buffer in enumerate(buffers):
        n = integer(buffer['byteLength'])
        require(n > 0)
        if 'uri' in buffer:
            require(len(embedded(buffer['uri'], ('application/octet-stream', 'application/gltf-buffer'))) == n)
        else:
            require(i == 0 and binary is not None and n <= binary <= n+3)
        lengths.append(n)
    if binary is not None:
        require(bool(buffers) and 'uri' not in buffers[0])
    for view in views:
        idx, start, n = integer(view['buffer']), integer(view.get('byteOffset', 0)), integer(view['byteLength'])
        require(idx < len(lengths) and n > 0 and start+n <= lengths[idx])
    for image in images:
        if 'uri' in image:
            require('bufferView' not in image)
            data = embedded(image['uri'], ('image/png', 'image/jpeg'))
            mime = image['uri'].split(';', 1)[0][5:]
            require(image.get('mimeType', mime) == mime)
        else:
            require(integer(image['bufferView']) < len(views) and image['mimeType'] in ('image/png', 'image/jpeg'))
            mime = image['mimeType']
            view = views[image['bufferView']]
            buffer = buffers[view['buffer']]
            start = view.get('byteOffset', 0)
            n = min(view['byteLength'], 8)
            if 'uri' in buffer:
                content = buffer['uri'].partition(',')[2]
                # Decode only the base64 groups covering the image header.
                first = start//3*4
                data = base64.b64decode(content[first:(start+n+2)//3*4], validate=True)[start%3:start%3+n]
            else:
                with path.open('rb') as file:
                    file.seek(binary_offset+start)
                    data = file.read(n)
        require(data.startswith(b'\x89PNG\r\n\x1a\n') if mime == 'image/png' else data.startswith(b'\xff\xd8\xff'))
    # ponytail: structural storage profile only; full mesh/accessor/import validation belongs to stage4.


def validate(path, fmt, preview):
    if not signature(path, fmt):
        raise Invalid('Format file tidak sesuai ekstensi')
    if FORMATS[fmt][0] == 'model':
        bounded([sys.executable, '-B', str(Path(__file__).resolve()), fmt, str(path)], 20)
    else:
        media(path, fmt, preview)


if __name__ == '__main__':
    # Separate resource-limited process for JSON and binary model parsing.
    fmt, filename = sys.argv[1:]
    if fmt == 'blend':
        blend(Path(filename))
    else:
        gltf(Path(filename), fmt)