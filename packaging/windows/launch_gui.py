"""Entry point for the frozen Windows build (PyInstaller starts here)."""

import sys

from hooklab.gui import launch

if __name__ == "__main__":
    sys.exit(launch(sys.argv[1:]))
