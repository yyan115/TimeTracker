#!/usr/bin/env bash
# Downloads the two official AppImage build tools and verifies their checksums.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
DIR="$ROOT/.build-tools"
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
