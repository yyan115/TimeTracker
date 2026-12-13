#!/usr/bin/env bash
# Builds build/time-tracker.appimage. Python and Qt are inside the AppImage, so an
# update of the system's Python or Qt does not affect the program.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

PYTHON_VERSION=3.14
QT_SERIES=6.12  # As the binding libraries are named.
CACHE=.build-tools
mkdir -p "$CACHE"

# A file is downloaded when it is missing, and always checked against its fixed checksum.
fetch() {
    local name="$1" url="$2" sum="$3"
    if [[ ! -f "$CACHE/$name" ]] || ! echo "$sum  $CACHE/$name" | sha256sum --check --status; then
        curl --fail --location --silent --show-error --output "$CACHE/$name" "$url"
    fi
    echo "$sum  $CACHE/$name" | sha256sum --check --quiet
}

# AppImage tools
fetch appimagetool \
    https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage \
    ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
fetch runtime-x86_64 \
    https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64 \
    2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d

chmod +x "$CACHE/appimagetool"

# Python, built to be copied anywhere (astral-sh/python-build-standalone)
fetch cpython-3.14.11.tar.gz \
    https://github.com/astral-sh/python-build-standalone/releases/download/20261211/cpython-3.14.11%2B20261211-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz \
    aaa35bdf0d0e1319bebdeb87b480c990ad47aecf3d76ac20bcfcb4f482907aaa
# Qt for Python, from the Qt project (PyPI)
SHIBOKEN=shiboken6-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl
PYSIDE=pyside6_essentials-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl
fetch "$SHIBOKEN" https://files.pythonhosted.org/packages/09/5d/9312919bf4b9697d55eab81345e7e549e0d45f0414452ef7624782f5721e/shiboken6-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl \
    d03e14ac31e1c14929ac3962120000165a14d87ffef518c6b06457786c1b6f03
fetch "$PYSIDE" https://files.pythonhosted.org/packages/84/58/7ecca315073e1ef37bacc1d5afcf005cb91a9ca1c98224d17cfd7bb252f4/pyside6_essentials-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl \
    a00502f8690532b30eb5a40fc2b9268cb43448c668030812f29b542c09f5cec2
# The licenses of Qt
fetch lgpl-3.0.txt https://www.gnu.org/licenses/lgpl-3.0.txt e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118
fetch gpl-3.0.txt https://www.gnu.org/licenses/gpl-3.0.txt 3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986

APPDIR=build/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/time-tracker" "$APPDIR/usr/share/licenses"
tar -xzf "$CACHE/cpython-3.14.11.tar.gz" -C "$APPDIR/usr"
PYTHON=$APPDIR/usr/python
"$PYTHON/bin/python3" -I -m pip install --quiet --no-index --no-deps --disable-pip-version-check \
    "$CACHE/$SHIBOKEN" "$CACHE/$PYSIDE"
cp "$CACHE/lgpl-3.0.txt" "$CACHE/gpl-3.0.txt" "$APPDIR/usr/share/licenses/"

# Only what the program loads is kept: these Python modules, Qt plugins and QML modules.
keep() {  # keep FOLDER NAME... removes everything else in the folder
    local folder="$1" entry
    shift
    for entry in "$folder"/*; do
        [[ " $* " == *" ${entry##*/} "* ]] || rm -rf "$entry"
    done
}
SITE=$PYTHON/lib/python$PYTHON_VERSION/site-packages
QT=$SITE/PySide6/Qt
keep "$SITE" PySide6 shiboken6
keep "$SITE/PySide6" __init__.py _config.py _git_pyside_version.py support lib Qt \
    "libpyside6.abi3.so.$QT_SERIES" "libpyside6qml.abi3.so.$QT_SERIES" \
    QtCore.abi3.so QtDBus.abi3.so QtGui.abi3.so QtNetwork.abi3.so QtOpenGL.abi3.so QtQml.abi3.so \
    QtQuick.abi3.so QtQuickControls2.abi3.so QtTest.abi3.so QtWidgets.abi3.so
keep "$QT" lib plugins qml
keep "$QT/plugins" platforms platformthemes iconengines imageformats platforminputcontexts \
    wayland-decoration-client wayland-graphics-integration-client wayland-shell-integration xcbglintegrations
keep "$QT/plugins/platforms" libqwayland.so libqxcb.so libqoffscreen.so
keep "$QT/plugins/platformthemes" libqxdgdesktopportal.so
keep "$QT/plugins/imageformats" libqsvg.so libqjpeg.so libqgif.so libqico.so
keep "$QT/plugins/platforminputcontexts" libcomposeplatforminputcontextplugin.so libibusplatforminputcontextplugin.so
keep "$QT/qml" Qt QtCore QtQml QtQuick
keep "$QT/qml/Qt" labs
keep "$QT/qml/Qt/labs" folderlistmodel
keep "$QT/qml/QtQuick" libqtquick2plugin.so qmldir Controls Dialogs Layouts Templates Window
keep "$QT/qml/QtQuick/Controls" libqtquickcontrols2plugin.so qmldir Basic impl
# Keeps only the Qt libraries that the remaining files link to.
needed=$(find "$SITE" -name '*.so*' ! -path "$QT/lib/*" -exec env LD_LIBRARY_PATH="$QT/lib" ldd {} + 2>/dev/null)
for library in "$QT"/lib/libQt6*.so.6; do
    [[ "$needed" == *"${library##*/} "* ]] || rm "$library"
done
# The parts of Python that a window and a recorder never use.
rm -rf "$PYTHON"/lib/{itcl*,tcl*,tk*,thread*,libtcl*,pkgconfig,libncursesw*} "$PYTHON"/include "$PYTHON"/share
rm -rf "$PYTHON/lib/python$PYTHON_VERSION"/{ensurepip,idlelib,tkinter,turtledemo,test}
rm -f "$PYTHON"/bin/{pip,idle,pydoc,pyside6-}* "$PYTHON"/bin/*-config
find "$APPDIR" -name __pycache__ -type d -prune -exec rm -rf {} +

cp -r src/main.py src/timetracker "$APPDIR/usr/lib/time-tracker/"
find "$APPDIR/usr/lib/time-tracker" -name __pycache__ -type d -prune -exec rm -rf {} +
cp src/timetracker/icon.svg "$APPDIR/time-tracker.svg"
cat > "$APPDIR/time-tracker.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Time Tracker
Comment=Records the windows you use
Exec=AppRun
Icon=time-tracker
Categories=Utility;
Terminal=false
StartupWMClass=time-tracker
DESKTOP
cat > "$APPDIR/AppRun" <<'APPRUN'
#!/bin/sh
# Runs with the Python and Qt inside the AppImage. Variables of the desktop that would
# make Qt load parts of the system's Qt are removed.
HERE="$(dirname -- "$(readlink -f -- "$0")")"
unset QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH QML_IMPORT_PATH QML2_IMPORT_PATH QT_QUICK_CONTROLS_STYLE
# No compiled QML or shader cache is written, so removal leaves no files behind.
export QML_DISABLE_DISK_CACHE=1 QSG_RHI_DISABLE_DISK_CACHE=1 QT_DISABLE_SHADER_DISK_CACHE=1
exec "$HERE/usr/python/bin/python3" -I -B "$HERE/usr/lib/time-tracker/main.py" "$@"
APPRUN
chmod 755 "$APPDIR/AppRun"

# QtTest is in the folder for the tests, and is left out of the AppImage.
cat > build/not-shipped <<EOF
usr/python/lib/python$PYTHON_VERSION/site-packages/PySide6/QtTest.abi3.so
usr/python/lib/python$PYTHON_VERSION/site-packages/PySide6/Qt/lib/libQt6Test.so.6
EOF
ARCH=x86_64 "$CACHE/appimagetool" --appimage-extract-and-run --no-appstream \
    --exclude-file build/not-shipped --runtime-file "$CACHE/runtime-x86_64" "$APPDIR" build/time-tracker.appimage
