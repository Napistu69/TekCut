"""python -m tekstudio  (GUI)  |  python -m tekstudio probe|keyframes|cut|export|diagnose ...  (CLI)"""
import sys

from .entry import main

if __name__ == "__main__":
    sys.exit(main())
