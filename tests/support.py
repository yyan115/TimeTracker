"""Shared setup for the unit tests: makes the package importable."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SOURCE))
sys.dont_write_bytecode = True


class TemporaryHome(unittest.TestCase):
    """Points every XDG directory at a temporary folder."""

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.root = Path(self._directory.name)
        self._saved = dict(os.environ)
        os.environ.update(
            XDG_DATA_HOME=str(self.root / "data"), XDG_CONFIG_HOME=str(self.root / "config"),
            XDG_RUNTIME_DIR=str(self.root / "run"))
        (self.root / "run").mkdir(mode=0o700)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved)
        self._directory.cleanup()
