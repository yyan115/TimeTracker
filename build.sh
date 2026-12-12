#!/usr/bin/env bash
# Builds build/time-tracker.appimage.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

output=build/time-tracker.appimage

./packaging/fetch-tools.sh

APPDIR=build/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/time-tracker"
cp -r src/main.py src/timetracker "$APPDIR/usr/lib/time-tracker/"
find "$APPDIR" -name __pycache__ -type d -prune -exec rm -rf {} +
install -m 755 packaging/AppRun "$APPDIR/AppRun"
cp packaging/time-tracker.desktop "$APPDIR/"
cp src/timetracker/icon.svg "$APPDIR/time-tracker.svg"

ARCH=x86_64 .build-tools/appimagetool --appimage-extract-and-run --no-appstream \
    --runtime-file .build-tools/runtime-x86_64 "$APPDIR" "$output"
