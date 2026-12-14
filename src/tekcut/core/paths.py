"""Where TekCut keeps its own files: settings, the capability cache and the export log.

Windows: %APPDATA%\\TekCut   macOS: ~/Library/Application Support/TekCut   Linux: ~/.config/tekcut
TEKCUT_CONFIG_DIR overrides it (tests and portable use).

TekCut was called TekStudio up to v0.1.0. The first time TekCut starts and has no settings folder of its own yet,
it COPIES the old TekStudio folder across (settings, look, export log). The old folder is never changed or deleted.
"""
from __future__ import annotations

import os
import shutil
import sys
import uuid
from pathlib import Path


def _base_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def default_config_dir() -> Path:
    return _base_dir() / ("tekcut" if sys.platform not in ("win32", "darwin") else "TekCut")


def legacy_config_dir() -> Path:
    """The settings folder TekStudio v0.1.0 used."""
    return _base_dir() / ("tekstudio" if sys.platform not in ("win32", "darwin") else "TekStudio")


def migrate_legacy_config(new: Path, old: Path) -> bool:
    """Copy the old TekStudio settings folder to the new TekCut one, once.

    Only when `new` does not exist yet and `old` does. Never touches `old`. The copy is built next to `new` and renamed
    into place, so a copy that dies half-way leaves no half-filled folder behind. Returns True when it copied."""
    if new.exists() or not old.is_dir():
        return False
    tmp = new.with_name(f".{new.name}-migrating-{uuid.uuid4().hex[:8]}")
    try:
        new.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(old, tmp)
        os.replace(tmp, new)
        return True
    except OSError:
        shutil.rmtree(tmp, ignore_errors=True)
        return False


def config_dir() -> Path:
    env = os.environ.get("TEKCUT_CONFIG_DIR")
    if env:
        p = Path(env)
    else:
        p = default_config_dir()
        migrate_legacy_config(p, legacy_config_dir())
    p.mkdir(parents=True, exist_ok=True)
    return p


def log_dir() -> Path:
    p = config_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def export_log_path() -> Path:
    return log_dir() / "exports.log"
