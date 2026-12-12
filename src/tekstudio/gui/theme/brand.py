"""Brand pieces shared by every TekTribe tool in the glass kit: the app icon and the two-colour split title.

Split title: TekDex draws its wordmark with a hard colour break, "Tek" in cyan (#00d4ff) and "Dex" in
emerald (#00ff88), in one word with no extra spacing (see TekDex's brand export script). The glass kit
does the same with theme colours instead of fixed ones: the first part uses the theme's accent colour and
the second part its button ("action") colour, so custom colours chosen in Settings apply too.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QWidget

from .manager import manager

# Roles a title part may use. Names match Theme fields.
TITLE_ROLES = ("accent", "action", "text", "text_dim")


def role_colour(role: str) -> QColor:
    t = manager().theme
    return QColor(getattr(t, role, t.accent))


def split_name(name: str, prefix: str = "Tek") -> tuple[str, str]:
    "'Tek' + 'Tool' -> ('Tek', 'Tool'). Names that do not start with the prefix are not split."
    if prefix and name.startswith(prefix) and len(name) > len(prefix):
        return prefix, name[len(prefix):]
    return name, ""


class SplitTitle(QLabel):
    """A title in two colours: `first` in the accent colour, `second` in the button colour.

    SplitTitle("Tek", "Grab")            -> Tek (accent) + Grab (action)
    Roles are parameters: first_role / second_role, any of TITLE_ROLES.
    """

    def __init__(self, first: str, second: str = "", first_role: str = "accent", second_role: str = "action",
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._first, self._second = first, second
        self.first_role, self.second_role = first_role, second_role
        self.setTextFormat(Qt.RichText)
        self.setAccessibleName(first + second)
        manager().changed.connect(self._refresh)
        self._refresh()

    @classmethod
    def from_name(cls, name: str, prefix: str = "Tek", **kw) -> "SplitTitle":
        a, b = split_name(name, prefix)
        return cls(a, b, **kw)

    def parts(self) -> tuple[str, str]:
        return self._first, self._second

    def minimumSizeHint(self):
        """A heading may be clipped rather than push a narrow page wider."""
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QFontMetrics
        base = super().minimumSizeHint()
        return QSize(min(base.width(), QFontMetrics(self.font()).horizontalAdvance("mmmm")), base.height())

    def _refresh(self) -> None:
        c1 = role_colour(self.first_role).name()
        c2 = role_colour(self.second_role).name()
        esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")  # noqa: E731
        self.setText(f'<span style="color:{c1}">{esc(self._first)}</span>'
                     f'<span style="color:{c2}">{esc(self._second)}</span>')


class AppLogo(QWidget):
    """The app's own icon image (the .ico / .png made for the exe), shown in the title bar and About.
    Falls back to nothing if the file is missing; callers can use AppMark for the drawn placeholder."""

    def __init__(self, icon_path, size: int = 18, parent: QWidget | None = None):
        super().__init__(parent)
        from PySide6.QtCore import QSize
        k = min(manager().base_px / 14, 2.5)
        side = round(size * k)
        self.setFixedSize(side, side)
        icon = QIcon(str(icon_path)) if icon_path else QIcon()
        self._pm: QPixmap = icon.pixmap(QSize(side * 2, side * 2)) if not icon.isNull() else QPixmap()

    def has_image(self) -> bool:
        return not self._pm.isNull()

    def paintEvent(self, ev):
        if self._pm.isNull():
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
        p.drawPixmap(QRectF(self.rect()), self._pm, QRectF(self._pm.rect()))
        p.end()
