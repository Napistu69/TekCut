"""Where TekStudio keeps its own files: settings, the capability cache and the export log.

Windows: %APPDATA%\\TekStudio   macOS: ~/Library/Application Support/TekStudio   Linux: ~/.config/tekstudio
TEKSTUDIO_CONFIG_DIR overrides it (tests and portable use)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def config_dir() -> Path:
    env = os.environ.get("TEKSTUDIO_CONFIG_DIR")
    if env:
        p = Path(env)
    elif sys.platform == "win32":
        p = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "TekStudio"
    elif sys.platform == "darwin":
        p = Path.home() / "Library" / "Application Support" / "TekStudio"
    else:
        p = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "tekstudio"
    p.mkdir(parents=True, exist_ok=True)
    return p


def log_dir() -> Path:
    p = config_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def export_log_path() -> Path:
    return log_dir() / "exports.log"
