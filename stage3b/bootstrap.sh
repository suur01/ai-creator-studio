#!/bin/sh
# Tahap 2: no Flask, production venv, global PATH changes or privilege elevation.
set -eu
if [ "$(/usr/bin/uname -sm)" != 'Linux x86_64' ]; then
    echo 'BLOCKED: Linux x86_64 required; Windows NOT READY' >&2
    exit 1
fi
if [ ! -x /usr/bin/python3 ] || ! /usr/bin/python3 -I -B -c 'import sys, tarfile; sys.exit(not hasattr(tarfile, "data_filter"))'; then
    echo 'BLOCKED: trusted OS Python with tarfile.data_filter required. Provide it manually; no system installation performed.' >&2
    exit 1
fi
ROOT=$(CDPATH='' cd -- "$(/usr/bin/dirname -- "$0")" && pwd -P)
exec /usr/bin/python3 -I -B "$ROOT/setup_linux.py" "$@"