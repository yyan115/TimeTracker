#!/usr/bin/env bash
# Builds build/activity-log.appimage.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

output=build/activity-log.appimage

./packaging/fetch-tools.sh

APPDIR=build/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/activity-log"
cp -r src/main.py src/activitylog "$APPDIR/usr/lib/activity-log/"
find "$APPDIR" -name __pycache__ -type d -prune -exec rm -rf {} +
install -m 755 packaging/AppRun "$APPDIR/AppRun"
cp packaging/activity-log.desktop "$APPDIR/"
cp src/activitylog/icon.svg "$APPDIR/activity-log.svg"

ARCH=x86_64 .build-tools/appimagetool --appimage-extract-and-run --no-appstream \
    --runtime-file .build-tools/runtime-x86_64 "$APPDIR" "$output"
