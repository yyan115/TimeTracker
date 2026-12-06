"""Chart colors for apps.

An app keeps its color from one view to the next, so the most used apps are
given numbered slots that are saved. Apps without a slot are drawn in gray.
"""
import json

from . import paths

SLOTS = 8
# The bare desktop is not an app and stays gray.
NEUTRAL = ("Desktop",)


def assign(previous, ranked, slots=SLOTS):
    """`previous` maps apps to slots. `ranked` names apps, the most used first."""
    wanted = [app for app in ranked if app not in NEUTRAL][:slots]
    result = {}
    for app in wanted:
        slot = previous.get(app)
        if isinstance(slot, int) and 0 <= slot < slots and slot not in result.values():
            result[app] = slot
    free = [slot for slot in range(slots) if slot not in result.values()]
    # Slots of apps that are no longer among the most used go last.
    taken = {slot for slot in previous.values() if isinstance(slot, int)}
    free.sort(key=lambda slot: (slot in taken, slot))
    for app in wanted:
        if app not in result:
            result[app] = free.pop(0)
    return result


def _file():
    return paths.config_dir() / "colors.json"


def load():
    try:
        saved = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def update(ranked):
    previous = load()
    result = assign(previous, ranked)
    if result != previous:
        try:
            paths.ensure_private(paths.config_dir())
            paths.write_atomic(_file(), json.dumps(result) + "\n")
        except OSError:
            pass  # The colors still apply to this window.
    return result
