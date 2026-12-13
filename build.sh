#!/usr/bin/env bash
# Builds the packages of Time Tracker into build/.
#   ./build.sh            both
#   ./build.sh appimage   build/time-tracker.appimage, with Python and Qt inside
#   ./build.sh flatpak    build/time-tracker.flatpak, on KDE's runtime and Qt's PySide base app
# An update of the system's Python or Qt affects neither.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

ID=io.github.yyan115.TimeTracker

appimage() {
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
    # The licenses of the libraries inside Python, from its build project, and of ICU inside Qt.
    declare -A LIBRARIES=(
        [cpython]=86e61415828a8b5b06ec8d024e6f086ce155a8b85fd0c419c0ba4dc004e74fdd
        [openssl-3]=7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a
        [sqlite]=38bef3d28b24f145ea293bd3b6eb4b20396982abc8303128fb493986ea5bc719
        [zlib]=e32ff4e00d9d94930537635291da39e7e612703334bf6fde8c7f1686fe8a45a2
        [zlib-ng]=6c9f0d975b41afaa34d22f55bb8986ce69e5cb7ad327cb2b28820cd425edf5ee
        [liblzma]=9a4062de0a2c388a98cf35a35d348b62fa97c838a71c3c28ee1a2d7d0a565b02
        [bzip2]=1f38bbc7caacafd65169276d759c0d88c991b753b643ce35d0e45ea1971dd441
        [libffi]=deaf3a42effb551a5b140fa9afefed183a27f1341c6d1bf430d106a5e6931fc0
        [expat]=122f2c27000472a201d337b9b31f7eb2b52d091b02857061a8880371612d9534
        [mpdecimal]=669512af7219f58be03a398766d7c9da11a3b3df9d3f05cb74c5ceca25c8da3b
        [libuuid]=122ee1f7e258f2c3c0e538a75c037684f420454bf3850ddc74ce750bbf5fe86b
        [libedit]=29cea33c32bbc9785142386377915612a2fa786482c46843383384aded2e09b1
        [zstd]=7055266497633c9025b777c78eb7235af13922117480ed5c674677adc381c9d8
        [bdb]=3bdff06e69991c94664f2ef5c5f8096f60b7dbec071756ea6cc26b445e06ec5b
    )
    for library in "${!LIBRARIES[@]}"; do
        fetch "LICENSE.$library.txt" \
            "https://raw.githubusercontent.com/astral-sh/python-build-standalone/20261211/LICENSE.$library.txt" \
            "${LIBRARIES[$library]}"
    done
    fetch icu.txt https://raw.githubusercontent.com/unicode-org/icu/release-73-2/icu4c/LICENSE \
        f3005e195ff74d8812cc1f182a1c446fab678d70a10e3dada497585befee5416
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
    # The licenses of everything inside, with where to get the sources.
    cp "$CACHE/lgpl-3.0.txt" "$CACHE/gpl-3.0.txt" "$CACHE/icu.txt" "$APPDIR/usr/share/licenses/"
    cp "$CACHE"/LICENSE.*.txt "$APPDIR/usr/share/licenses/"
    cp packaging/THIRD_PARTY.txt "$APPDIR/usr/share/licenses/"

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
    cp src/timetracker/icon.svg "$APPDIR/$ID.svg"
    sed 's/^Exec=.*/Exec=AppRun/' "packaging/$ID.desktop" > "$APPDIR/$ID.desktop"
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
}

flatpak_bundle() {
    command -v flatpak >/dev/null || { echo "flatpak is needed to build the Flatpak." >&2; return 1; }
    local builder=(flatpak-builder)
    command -v flatpak-builder >/dev/null || builder=(flatpak run org.flatpak.Builder)
    "${builder[@]}" --user --force-clean --install-deps-from=flathub \
        --state-dir=build/flatpak-state --repo=build/flatpak-repo build/flatpak "packaging/$ID.yml"
    flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo \
        build/flatpak-repo build/time-tracker.flatpak "$ID"
}

case "${1:-both}" in
    appimage) appimage ;;
    flatpak) flatpak_bundle ;;
    both)
        appimage
        flatpak_bundle
        ;;
    *) echo "Usage: ./build.sh [appimage|flatpak]" >&2; exit 2 ;;
esac
