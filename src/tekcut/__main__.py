"""python -m tekcut  (GUI)  |  python -m tekcut probe|keyframes|cut|export|diagnose ...  (CLI)"""
import sys

from .entry import main

if __name__ == "__main__":
    sys.exit(main())
