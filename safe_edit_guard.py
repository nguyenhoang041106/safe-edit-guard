"""Safe-edit guard: see README.md. Press F5 in Thonny, or run: python safe_edit_guard.py --help"""
import sys

from guard.commands import start

if __name__ == "__main__":
    sys.exit(start())
