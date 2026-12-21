#!/bin/sh
# Run from a source checkout on a Mac with Anki Desktop installed.
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
    ""|--desktop) ;;
    *) echo "Usage: sh tests/release.sh [--desktop]" >&2; exit 2 ;;
esac
contents="${ANKI_CONTENTS:-/Applications/Anki.app/Contents}"
python="$contents/Frameworks/Python.framework/Versions/Current/bin/python3"
if [ ! -x "$python" ]; then
    echo "Set ANKI_CONTENTS to the Contents folder of Anki.app with bundled Python." >&2
    exit 1
fi
archive=dist/mmdl.ankiaddon
python3 -m pytest -q
python3 build_package.py --output "$archive"
python3 -m zipfile -t "$archive"
export PYTHONPATH="$contents/Resources/app_packages"
"$python" tests/smoke_dialogs.py
"$python" tests/smoke_install.py "$archive"
"$python" tests/smoke_anki.py "$archive"
if [ "${1:-}" = --desktop ]; then
    "$python" -u tests/smoke_desktop.py "$archive"
fi
shasum -a 256 "$archive"
