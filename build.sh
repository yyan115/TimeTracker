#!/usr/bin/env bash
# Builds build/time-tracker.appimage.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

# The two official AppImage build tools, downloaded once and checked against fixed checksums.
DIR=.build-tools
mkdir -p "$DIR"
fetch() {
    local name="$1" url="$2" sum="$3"
    if [[ ! -f "$DIR/$name" ]] || ! echo "$sum  $DIR/$name" | sha256sum --check --status; then
        curl --fail --location --silent --show-error --output "$DIR/$name" "$url"
    fi
    echo "$sum  $DIR/$name" | sha256sum --check --quiet
    chmod +x "$DIR/$name"
}

fetch appimagetool \
    https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage \
    ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
fetch runtime-x86_64 \
    https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64 \
    2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d

APPDIR=build/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/time-tracker"
cp -r src/main.py src/timetracker "$APPDIR/usr/lib/time-tracker/"
find "$APPDIR" -name __pycache__ -type d -prune -exec rm -rf {} +
cp src/timetracker/icon.svg "$APPDIR/time-tracker.svg"
cat > "$APPDIR/time-tracker.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Time Tracker
Comment=Record of the windows you use
Exec=AppRun
Icon=time-tracker
Categories=Utility;
Terminal=false
StartupWMClass=time-tracker
DESKTOP
cat > "$APPDIR/AppRun" <<'APPRUN'
#!/bin/sh
# Runs with the system Python and Qt. User site packages are ignored.
HERE="$(dirname -- "$(readlink -f -- "$0")")"
if ! /usr/bin/python3 -P -s -c "import PySide6.QtDBus, PySide6.QtQuickControls2" 2>/dev/null; then
    echo "Time Tracker requires Python 3 and PySide6 (python3-pyside6)." >&2
    exit 1
fi
# No compiled QML or shader cache is written, so removal leaves no files behind.
export QML_DISABLE_DISK_CACHE=1 QSG_RHI_DISABLE_DISK_CACHE=1 QT_DISABLE_SHADER_DISK_CACHE=1
exec /usr/bin/python3 -P -s -B "$HERE/usr/lib/time-tracker/main.py" "$@"
APPRUN
chmod 755 "$APPDIR/AppRun"

ARCH=x86_64 "$DIR/appimagetool" --appimage-extract-and-run --no-appstream \
    --runtime-file "$DIR/runtime-x86_64" "$APPDIR" build/time-tracker.appimage
