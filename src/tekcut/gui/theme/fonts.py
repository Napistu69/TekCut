"""Pick the best UI font that is actually installed."""
from __future__ import annotations

from PySide6.QtGui import QFontDatabase

# Windows 11 ships Segoe UI Variable; Windows 10 has Segoe UI. The rest are open-source look-alikes for other systems.
UI_FAMILIES = ["Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "Inter", "Noto Sans", "Open Sans", "Helvetica Neue", "Arial"]
MONO_FAMILIES = ["Cascadia Mono", "Cascadia Code", "Consolas", "JetBrains Mono", "DejaVu Sans Mono", "Courier New"]


def _first_installed(candidates: list[str], fallback: str) -> str:
    have = set(QFontDatabase.families())
    for name in candidates:
        if name in have:
            return name
    return fallback


def ui_family() -> str:
    return _first_installed(UI_FAMILIES, "sans-serif")


def mono_family() -> str:
    return _first_installed(MONO_FAMILIES, "monospace")


def installed_families() -> list[str]:
    return sorted({n for n in QFontDatabase.families() if not n.startswith("@")}, key=str.lower)
