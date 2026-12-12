"""TekStudio's own settings (settings.json in the config folder). The look lives in appearance.json (glass kit)."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from .core.paths import config_dir

SETTINGS_FILE = "settings.json"


@dataclass
class Settings:
    snap_to_keyframes: bool = True          # default for new projects
    check_updates_on_start: bool = False    # OFF by default: TekStudio never goes online unless you ask
    volume: int = 80
    muted: bool = False
    last_dir: str = ""
    default_preset: str = "lossless-copy"
    window_zoomed: bool = False
    path: str = ""

    @classmethod
    def load(cls, path: str | os.PathLike | None = None) -> "Settings":
        p = Path(path) if path else config_dir() / SETTINGS_FILE
        s = cls(path=str(p))
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return s
        if isinstance(data, dict):
            for f in fields(cls):
                if f.name != "path" and f.name in data and type(data[f.name]) is type(getattr(s, f.name)):
                    setattr(s, f.name, data[f.name])
        s.volume = max(0, min(100, s.volume))
        return s

    def save(self) -> None:
        p = Path(self.path) if self.path else config_dir() / SETTINGS_FILE
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".settings-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({k: v for k, v in asdict(self).items() if k != "path"}, fh, indent=2)
        os.replace(tmp, p)
