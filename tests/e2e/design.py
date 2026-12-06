"""How to move around the layout under test. The checks themselves are in ui.py.

AL_DESIGN names the layout: a, b or c. Each has its own file in designs/, which
only opens pages and scrolls.
"""
import importlib
import os

_module = importlib.import_module("designs." + os.environ.get("AL_DESIGN", "b"))
globals().update({name: value for name, value in vars(_module).items() if not name.startswith("__")})
