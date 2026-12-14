"""Page layout helpers shared by every glass screen: scroll area, centred column, page header."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QBoxLayout, QFrame, QGridLayout, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget)

from .widgets import label, mgr


def k() -> float:
    """Size factor: 1.0 at the default 14 px body text; everything scales with the chosen font size."""
    return mgr().base_px / 14


def px(value: float) -> int:
    return round(value * k())


def pad(value: float) -> int:
    """Like px() but grows at most 2.5x: for margins and gaps, which must not eat the window at huge text sizes."""
    return round(value * min(k(), 2.5))


def scrolled(inner: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    # Horizontal scrolling is only a last resort: pages reflow, but if something still cannot fit, it stays reachable.
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    sa.viewport().setAutoFillBackground(False)
    inner.setAutoFillBackground(False)
    sa.setWidget(inner)
    return sa


def centered(inner: QWidget, max_w: int = 1560) -> QVBoxLayout:
    """Page content in a centred column no wider than max_w, so 4K windows don't stretch cards across the screen."""
    outer = QHBoxLayout(inner)
    outer.setContentsMargins(0, 0, 0, 0)
    col = QWidget()
    col.setMaximumWidth(px(max_w))
    col.setAutoFillBackground(False)
    outer.addStretch(1)
    outer.addWidget(col, 100)
    outer.addStretch(1)
    return QVBoxLayout(col)


def page_margins() -> tuple[int, int, int, int]:
    side = min(pad(34), round(34 * 1.6))          # sides stop growing early: at huge text they would eat the window
    return (side, pad(22), side, pad(26))


def scroll_page(owner: QWidget, spacing: int = 14) -> QVBoxLayout:
    """Give owner a scrolling, centred page body and return the column layout to fill."""
    outer = QVBoxLayout(owner)
    outer.setContentsMargins(0, 0, 0, 0)
    inner = QWidget()
    owner.scroll = scrolled(inner)
    outer.addWidget(owner.scroll)
    root = centered(inner)
    root.setContentsMargins(*page_margins())
    root.setSpacing(px(spacing))
    return root


class HeaderRow(QWidget):
    """Page heading with an optional control on the right. When the page is too narrow for both side by side
    (large text / UI scale), the control drops under the heading instead of forcing the page wider."""

    def __init__(self, title: str, sub: str, right: QWidget | None = None, parent=None):
        super().__init__(parent)
        self.right = right
        self._box = QBoxLayout(QBoxLayout.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, px(10))
        self._box.setSpacing(px(14))
        col = QVBoxLayout()
        col.setSpacing(2)
        self._title = label(title, "h1")
        self._sub = label(sub, "dim", wrap=True)
        col.addWidget(self._title)
        col.addWidget(self._sub)
        self._box.addLayout(col, 1)
        if right is not None:
            self._box.addWidget(right, 0, Qt.AlignBottom)
        self._stacked = False

    def _text_min(self) -> int:
        return max(self._title.minimumSizeHint().width(), self._sub.minimumSizeHint().width())

    def _need_side_by_side(self) -> int:
        if self.right is None:
            return 0
        fm = self._title.fontMetrics()
        return min(fm.horizontalAdvance(self._title.text()), px(260)) + self._text_min() // 2 \
            + self.right.sizeHint().width() + self._box.spacing()

    def minimumSizeHint(self):
        from PySide6.QtCore import QSize
        base = super().minimumSizeHint()
        w = max(self._text_min(), self.right.minimumSizeHint().width() if self.right is not None else 0)
        return QSize(min(base.width(), w), base.height())

    def resizeEvent(self, e):
        if self.right is not None:
            stacked = self.width() < self._need_side_by_side()
            if stacked != self._stacked:
                self._stacked = stacked
                self._box.setDirection(QBoxLayout.TopToBottom if stacked else QBoxLayout.LeftToRight)
                self._box.setAlignment(self.right, Qt.AlignLeft if stacked else Qt.AlignBottom)
                self.updateGeometry()
        super().resizeEvent(e)


class SideBySide(QWidget):
    """A fixed-size piece (thumbnail, logo) beside a flexible one (text). When the row is too narrow for both,
    the fixed piece goes on top and the text below, so neither forces the page wider."""

    def __init__(self, side: QWidget, main: QWidget, min_main: int = 220, spacing: int = 16, parent=None):
        super().__init__(parent)
        self.side, self.main, self.min_main = side, main, px(min_main)
        self._box = QBoxLayout(QBoxLayout.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(px(spacing))
        self._box.addWidget(side, 0, Qt.AlignTop)
        self._box.addWidget(main, 1)
        self._stacked = False

    def minimumSizeHint(self):
        from PySide6.QtCore import QSize
        base = super().minimumSizeHint()
        return QSize(max(self.side.sizeHint().width(), self.side.minimumWidth(), self.main.minimumSizeHint().width()),
                     base.height())

    def resizeEvent(self, e):
        side_w = max(self.side.sizeHint().width(), self.side.minimumWidth())
        stacked = self.width() < side_w + self._box.spacing() + self.min_main
        if stacked != self._stacked:
            self._stacked = stacked
            self._box.setDirection(QBoxLayout.TopToBottom if stacked else QBoxLayout.LeftToRight)
            self.updateGeometry()
        super().resizeEvent(e)


def header(title: str, sub: str, right: QWidget | None = None) -> HeaderRow:
    return HeaderRow(title, sub, right)


def hline() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background:{mgr().theme.border}; border:none;")
    return line


class FlowColumns(QWidget):
    """Side-by-side columns that stack on top of each other when there is not enough width for them
    (large font or UI scale, small window). Each column is a QVBoxLayout to fill."""

    def __init__(self, count: int = 2, spacing: int = 18, min_col_width: int = 440, parent=None):
        super().__init__(parent)
        self.spacing_px = px(spacing)
        self.min_col = px(min_col_width)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(self.spacing_px)
        self.columns: list[QVBoxLayout] = []
        self.holders: list[QWidget] = []
        for _ in range(count):
            holder = QWidget()
            lay = QVBoxLayout(holder)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(self.spacing_px)
            self.holders.append(holder)
            self.columns.append(lay)
        self.stacked: bool | None = None
        self._arrange(False)

    def _arrange(self, stacked: bool) -> None:
        if stacked == self.stacked:
            return
        self.stacked = stacked
        for h in self.holders:
            self.grid.removeWidget(h)
        for i, h in enumerate(self.holders):
            if stacked:
                self.grid.addWidget(h, i, 0)
            else:
                self.grid.addWidget(h, 0, i)
            self.grid.setColumnStretch(i, 0 if stacked else 1)

    def minimumSizeHint(self):
        """Only as wide as the widest single column: side-by-side is a preference, not a floor."""
        from PySide6.QtCore import QSize
        base = super().minimumSizeHint()
        one = max((h.minimumSizeHint().width() for h in self.holders), default=0)
        return QSize(min(base.width(), one), base.height())

    def needed_width(self) -> int:
        return self.min_col * len(self.holders) + self.spacing_px * (len(self.holders) - 1)

    def resizeEvent(self, e):
        self._arrange(self.width() < self.needed_width())
        super().resizeEvent(e)


class Box(QWidget):
    """Plain container widget with a vertical layout (margins 0)."""

    def __init__(self, spacing: int = 0, parent=None):
        super().__init__(parent)
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.layout_.setSpacing(spacing)


class WrapGrid(QWidget):
    """A grid of same-sized tiles that uses fewer columns when it is narrow (large text / UI scale)."""

    def __init__(self, max_cols: int = 4, spacing: int = 8, parent=None):
        super().__init__(parent)
        self.max_cols = max_cols
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(px(spacing))
        self.items: list[QWidget] = []
        self.cols = max_cols

    def add(self, w: QWidget) -> None:
        self.items.append(w)
        self._place(self.cols)

    def _place(self, cols: int) -> None:
        self.cols = cols
        for w in self.items:
            self.grid.removeWidget(w)
        for i, w in enumerate(self.items):
            self.grid.addWidget(w, i // cols, i % cols, Qt.AlignLeft | Qt.AlignTop)
        for c in range(self.max_cols + 1):
            self.grid.setColumnStretch(c, 1 if c == cols else 0)

    def _cols_for(self, width: int) -> int:
        if not self.items:
            return self.max_cols
        # a fixed-size widget with no layout reports sizeHint -1, so also look at its minimum width
        tile = max(max(w.sizeHint().width(), w.minimumWidth(), w.minimumSizeHint().width()) for w in self.items)
        gap = self.grid.spacing()
        n = (width + gap) // max(1, tile + gap)
        return int(max(1, min(self.max_cols, n)))

    def minimumSizeHint(self):
        from PySide6.QtCore import QSize
        tile_w = max((w.minimumSizeHint().width() for w in self.items), default=0)
        tile_h = max((w.minimumSizeHint().height() for w in self.items), default=0)
        rows = len(self.items)          # worst case: one tile per row
        return QSize(tile_w, rows * tile_h + (rows - 1) * self.grid.spacing())

    def resizeEvent(self, e):
        cols = self._cols_for(self.width())
        if cols != self.cols:
            self._place(cols)
            self.updateGeometry()
        super().resizeEvent(e)
