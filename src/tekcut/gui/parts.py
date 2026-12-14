"""TekShift building blocks on top of the glass kit: rows that wrap, a switch with words, path labels."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QWidget

from .theme.flowlayout import FlowLayout
from .theme.layout import px
from .theme.manager import css_color, manager
from .theme.widgets import FitCombo, GlassCombo, ToggleSwitch, label

ZWSP = "\u200b"


def breakable(path: str) -> str:
    """A path that a wrapping label may break after each folder separator (long paths have no spaces)."""
    return (path or "").replace("\\", "\\" + ZWSP).replace("/", "/" + ZWSP)


def breakable_name(name: str, run: int = 14) -> str:
    """A file name a wrapping label may break inside: after _ - . and inside very long unbroken runs."""
    out, n = [], 0
    for ch in name or "":
        out.append(ch)
        n = 0 if ch.isspace() else n + 1
        if ch in "_-.)]" or n >= run:
            out.append(ZWSP)
            n = 0
    return "".join(out)


def tone_colour(tone: str | None):
    t = manager().theme
    return css_color({"good": t.ok, "warn": t.warn, "danger": t.danger, "gold": t.action}.get(tone or "", t.text))


class FlowBox(QWidget):
    """A row that wraps. Asks for room for everything on one line, but needs only its widest item."""

    def sizeHint(self) -> QSize:
        lay = self.layout()
        items = [lay.itemAt(i) for i in range(lay.count())]
        items = [it for it in items if it.widget() is None or not it.widget().isHidden()]
        if not items:
            return super().sizeHint()
        m = lay.contentsMargins()
        w = sum(it.sizeHint().width() for it in items) + lay.spacing() * (len(items) - 1) + m.left() + m.right()
        h = max(it.sizeHint().height() for it in items) + m.top() + m.bottom()
        return QSize(w, h)


def flow_box(spacing: int = 8) -> tuple[QWidget, FlowLayout]:
    w = FlowBox()
    f = FlowLayout(w, spacing=spacing)
    f.setContentsMargins(0, 0, 0, 0)
    sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
    sp.setHeightForWidth(True)
    w.setSizePolicy(sp)
    return w, f


def labelled(text: str, control: QWidget) -> QWidget:
    """A word and its control; the control drops under the word when the row is narrow."""
    box, f = flow_box(px(8))
    lb = label(text, "dim")
    lb.setWordWrap(False)
    f.addWidget(lb)
    f.addWidget(control)
    return box


class LabeledToggle(QWidget):
    """A switch with its words beside it. Clicking the words flips it too."""
    toggled = Signal(bool)

    def __init__(self, text: str, on: bool, tip: str = ""):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(px(8))
        self.switch = ToggleSwitch(on)
        self.text = label(text, wrap=True)          # big text: the words wrap instead of pushing the page wider
        h.addWidget(self.switch, 0, Qt.AlignVCenter)
        h.addWidget(self.text, 1, Qt.AlignVCenter)
        self.switch.toggled.connect(self.toggled.emit)
        self.setToolTip(tip)
        self.setAccessibleName(text)
        sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def sizeHint(self) -> QSize:
        fm = self.text.fontMetrics()
        w = self.switch.sizeHint().width() + self.layout().spacing() + fm.horizontalAdvance(self.text.text()) + 2
        return QSize(w, max(self.switch.sizeHint().height(), fm.height()))

    def minimumSizeHint(self) -> QSize:
        fm = self.text.fontMetrics()
        word = max((fm.horizontalAdvance(t) for t in self.text.text().split()), default=0)
        return QSize(self.switch.sizeHint().width() + self.layout().spacing() + word + 2, self.switch.sizeHint().height())

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, w: int) -> int:
        text_w = max(1, w - self.switch.sizeHint().width() - self.layout().spacing())
        return max(self.switch.sizeHint().height(), self.text.heightForWidth(text_w))

    def isChecked(self) -> bool:
        return self.switch.isChecked()

    def setChecked(self, on: bool):
        self.switch.setChecked(on)

    def mousePressEvent(self, e):
        self.switch.toggle()


SHORT_LABELS: dict = {}      # long label -> short label, filled by the app (see gui/editor.py)


class AdaptiveCombo(FitCombo):
    """A drop-down that shows its full words when there is room and its short words when there is not (very large
    text in a small window), so the chosen entry is always shown whole and never forces the page wider."""

    def __init__(self, items: list[str], current: int = 0, short: dict | None = None):
        super().__init__()
        short = short or {}
        self.full = list(items)
        self.short = [short.get(t, t) for t in items]
        self._compact = False
        self.addItems(self.full)
        self.setCurrentIndex(current)
        self.currentIndexChanged.connect(lambda _i: self.updateGeometry())

    def _width_for(self, text: str) -> int:
        base = GlassCombo.sizeHint(self)
        fm = self.fontMetrics()
        return base.width() - fm.horizontalAdvance("x") + fm.horizontalAdvance(text or "x") + round(manager().base_px * 1.6)

    def _height(self) -> int:
        return GlassCombo.sizeHint(self).height()

    def sizeHint(self) -> QSize:
        i = max(0, self.currentIndex())
        return QSize(self._width_for(self.full[i] if self.full else ""), self._height())

    def minimumSizeHint(self) -> QSize:
        i = max(0, self.currentIndex())
        return QSize(self._width_for(self.short[i] if self.short else ""), self._height())

    def _fit_words(self) -> None:
        i = max(0, self.currentIndex())
        compact = bool(self.full) and self.width() < self._width_for(self.full[i]) - 1
        if compact != self._compact:
            self._compact = compact
            words = self.short if compact else self.full
            self.blockSignals(True)
            for n, t in enumerate(words):
                self.setItemText(n, t)
                self.setItemData(n, self.full[n], Qt.ToolTipRole)
            self.blockSignals(False)
            self.setToolTip(self.full[i] if compact else "")

    def resizeEvent(self, e):
        self._fit_words()
        super().resizeEvent(e)

    def full_text(self) -> str:
        return self.full[self.currentIndex()] if self.full else ""


def fit_combo(items: list[str], current: int = 0, name: str = "") -> AdaptiveCombo:
    c = AdaptiveCombo(items, current, SHORT_LABELS)
    if name:
        c.setAccessibleName(name)
    return c
