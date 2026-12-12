"""One shared place that knows which theme is active and tells widgets when it changes."""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication
from PySide6.QtWidgets import QApplication

from . import fonts
from .custom import build_theme
from .palette import APPEARANCE_FILE, Appearance, Theme
from .qss import build_qss

_RGBA = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)")


def css_color(value: str, opacity: float = 1.0) -> QColor:
    """Turn '#rrggbb' or 'rgba(r,g,b,0.5)' into a QColor (QColor itself cannot read rgba())."""
    m = _RGBA.fullmatch(value.strip())
    if m:
        r, g, b = int(m[1]), int(m[2]), int(m[3])
        a = float(m[4]) if m[4] is not None else 1.0
        return QColor(r, g, b, round(255 * max(0.0, min(1.0, a * opacity))))
    c = QColor(value)
    if opacity != 1.0:
        c.setAlphaF(max(0.0, min(1.0, c.alphaF() * opacity)))
    return c


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self, appearance: Appearance | None = None, path: Path | None = None):
        """path: where appearance.json is saved (None = keep choices in memory only, e.g. tests/screenshots)."""
        super().__init__()
        self.appearance = appearance or Appearance()
        self.path = Path(path) if path else None
        self._cache_key = None
        self._cache = None

    def _effective(self):
        ap = self.appearance
        key = (ap.theme, tuple(sorted(ap.overrides().items())))
        if key != self._cache_key:
            self._cache = build_theme(ap.theme, ap.overrides())
            self._cache_key = key
        return self._cache

    @property
    def theme(self) -> Theme:
        """The theme in use: the chosen preset with any custom colours applied."""
        return self._effective()[0]

    @property
    def notes(self) -> list[str]:
        """Plain-language warnings about the custom colours (doctrine band, low contrast, adjustments)."""
        return list(self._effective()[1])

    def preview_theme(self, theme_key: str, overrides: dict) -> tuple[Theme, list[str]]:
        return build_theme(theme_key, overrides)

    @property
    def family(self) -> str:
        return self.appearance.font_family or fonts.ui_family()

    @property
    def scale_multiplier(self) -> float:
        """UI scale: Auto leaves Qt's own display scaling alone. A fixed percentage is absolute, like the other tools."""
        pct = self.appearance.ui_scale
        if not pct:
            return 1.0
        screen = QGuiApplication.primaryScreen()
        dpr = screen.devicePixelRatio() if screen else 1.0
        return (pct / 100.0) / max(0.5, dpr)

    @property
    def base_px(self) -> int:
        return max(8, round(self.appearance.base_px * self.scale_multiplier))

    def ui_font(self, scale: float = 1.0, weight: int | None = None) -> QFont:
        f = QFont(self.family)
        f.setPixelSize(max(8, round(self.base_px * scale)))
        if weight is not None:
            f.setWeight(QFont.Weight(weight))
        return f

    def mono_font(self, scale: float = 0.93) -> QFont:
        f = QFont(fonts.mono_family())
        f.setPixelSize(max(8, round(self.base_px * scale)))
        return f

    def apply(self, app: QApplication | None = None) -> None:
        app = app or QApplication.instance()
        if app is not None:
            app.setFont(self.ui_font())
            app.setStyleSheet(build_qss(self.theme, self.base_px, self.family, fonts.mono_family()))
        self.changed.emit()

    def save(self) -> bool:
        """Write appearance.json if this manager has a path. Returns False if it could not be written."""
        if self.path is None:
            return True
        try:
            self.appearance.save(self.path)
            return True
        except OSError:
            return False

    def set_appearance(self, **changes) -> None:
        for k, v in changes.items():
            setattr(self.appearance, k, v)
        self.save()
        self.apply()


_manager: ThemeManager | None = None


def manager() -> ThemeManager:
    """The app-wide theme manager. Until an app calls install(), it holds the defaults in memory."""
    global _manager
    if _manager is None:
        _manager = ThemeManager(Appearance())
    return _manager


def install(settings_dir: Path | None) -> ThemeManager:
    """Load <settings_dir>/appearance.json (defaults if missing) and make it the app-wide manager.

    Each app passes its own settings folder, so every TekTribe tool keeps its own look."""
    path = Path(settings_dir) / APPEARANCE_FILE if settings_dir else None
    m = ThemeManager(Appearance.load(path) if path else Appearance(), path)
    set_manager(m)
    return m


def set_manager(m: ThemeManager) -> None:
    global _manager
    _manager = m
