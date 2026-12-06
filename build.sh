#!/usr/bin/env bash
# Builds build/activity-log.appimage. With "--preview A", builds
# gallery/activity-log-design-a.appimage, which only opens the window and leaves
# the installed program, its recorder, autostart entry and widget as they are.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

preview=""
output=build/activity-log.appimage
if [[ "${1:-}" == "--preview" ]]; then
    preview="${2:?preview name missing}"
    output="gallery/activity-log-design-${preview,,}.appimage"
    mkdir -p gallery
fi

./packaging/fetch-tools.sh

APPDIR=build/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/activity-log"
cp -r src/main.py src/activitylog "$APPDIR/usr/lib/activity-log/"
find "$APPDIR" -name __pycache__ -type d -prune -exec rm -rf {} +
if [[ -n "$preview" ]]; then
    printf '%s\n' "$preview" > "$APPDIR/usr/lib/activity-log/activitylog/preview"
fi
install -m 755 packaging/AppRun "$APPDIR/AppRun"
cp packaging/activity-log.desktop "$APPDIR/"
cp src/activitylog/icon.svg "$APPDIR/activity-log.svg"

ARCH=x86_64 .build-tools/appimagetool --appimage-extract-and-run --no-appstream \
    --runtime-file .build-tools/runtime-x86_64 "$APPDIR" "$output"
