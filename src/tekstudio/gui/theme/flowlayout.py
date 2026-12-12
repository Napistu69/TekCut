"""A layout that puts widgets in a row and wraps onto the next line when the row is full.

Used so rows of controls (option switches, buttons) reflow instead of forcing the page wider than the window
at large font sizes or UI scales.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QSizePolicy


class FlowLayout(QLayout):
    def __init__(self, parent=None, spacing: int = 8):
        super().__init__(parent)
        self._items = []
        self.setSpacing(spacing)

    def addItem(self, item):
        self._items.append(item)

    def addSpacing(self, size: int):  # fixed spacers make no sense once rows wrap
        return None

    def addStretch(self, stretch: int = 0):
        return None

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(Qt.Orientation(0))

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y = area.x(), area.y()
        line_h = 0
        gap = self.spacing()
        for item in self._items:
            hint = item.sizeHint()
            # never wider than the row (an item that can shrink, like a combo with a short label, does so)
            w = max(min(hint.width(), area.width()), item.minimumSize().width())
            h = item.heightForWidth(w) if item.hasHeightForWidth() and w != hint.width() else hint.height()
            hint = QSize(w, max(h, hint.height()) if h < 0 else h)
            next_x = x + hint.width() + gap
            if next_x - gap > area.right() + 1 and line_h > 0:
                x = area.x()
                y = y + line_h + gap
                next_x = x + hint.width() + gap
                line_h = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()
