"""Entry point. Without arguments the window opens."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from timetracker.cli import main  # noqa: E402

sys.exit(main(sys.argv[1:]))
