"""Entry point for the frozen Windows build (PyInstaller cannot start a package with -m)."""
import sys

from bytebellcode.app import main

if __name__ == "__main__":
    sys.exit(main())
