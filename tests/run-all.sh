#!/usr/bin/env bash
# Builds the AppImage and runs every test. Takes about 40 minutes, mostly
# waiting for real delays. Logs and screenshots are written to build/e2e.
set -uo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export PYTHONDONTWRITEBYTECODE=1
failed=0

run() {
    local name="$1"
    shift
    local output
    if output="$("$@" 2>&1)"; then
        echo "ok    $name: $(grep -E 'passed|^OK|^Ran' <<<"$output" | tr '\n' ' ')"
    else
        echo "FAIL  $name"
        grep -E 'FAIL|Error|Traceback|passed' <<<"$output" | head -20
        failed=1
    fi
}

./build.sh >/dev/null 2>&1 || { echo "FAIL  build"; exit 1; }
rm -rf build/e2e

# The Python inside the AppImage runs the unit tests, as it runs the program.
PYTHON=build/AppDir/usr/python/bin/python3
run unit env QT_QPA_PLATFORM=offscreen "$PYTHON" -m unittest discover -s tests -t tests
run record python3 tests/e2e/session.py tests/e2e/record.py
run apps python3 tests/e2e/session.py tests/e2e/apps.py --no-lockscreen
for theme in light dark; do
    run "window-$theme" env AL_THEME=$theme python3 tests/e2e/session.py tests/e2e/ui.py
    run "widget-$theme" env AL_THEME=$theme python3 tests/e2e/session.py tests/e2e/widget.py --outputs 3
done
run layout python3 tests/e2e/session.py tests/e2e/layout.py --width 3440 --height 1920 --timeout 1800
run system python3 tests/e2e/session.py tests/e2e/system.py --xwayland
run scripts python3 tests/e2e/session.py tests/e2e/scripts.py
# No program error or screen warning may appear in any log, even where every check passed.
noise="$(grep -hE 'Traceback|recursive rearrange|Binding loop|timetracker/[^ ]*\.qml:[0-9]+|\.mount_[^ ]*\.qml:[0-9]+' \
    build/e2e/*.log 2>/dev/null | sort | uniq -c | head -10)"
if [[ -n "$noise" ]]; then
    echo "FAIL  errors or warnings in the logs"
    echo "$noise"
    failed=1
else
    echo "ok    logs: no program errors or screen warnings"
fi
exit $failed
