"""Mouse-wheel routing for scrolling pages (settings panel and main pages).

Qt sends a wheel event to the widget under the pointer. Combo boxes, sliders and spin boxes act on it
(changing their value) and, by default (focus policy WheelFocus), even grab keyboard focus from it. This module
makes one rule for the whole app:

* a combo box / slider / spin box only takes the wheel when it already has keyboard focus (the user clicked or
  tabbed into it); otherwise the wheel scrolls the scroll area under the pointer and the value never changes;
* to make "has focus" mean "the user chose it", every such control is given Qt.StrongFocus (click or Tab only),
  so the wheel itself can never focus it. This is applied to every widget as it is polished, so any tool using
  the theme kit gets it without code of its own.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QApplication, QComboBox,
                               QScrollBar, QTabBar, QWidget)

# controls that change their value on the wheel
VALUE_CONTROLS = (QComboBox, QAbstractSlider, QAbstractSpinBox, QTabBar)
# of those, the ones that take keyboard focus (scroll bars and tab bars do not, and must stay that way)
FOCUSABLE_VALUE_CONTROLS = (QComboBox, QAbstractSlider, QAbstractSpinBox)


def _is_value_control(w: QWidget) -> bool:
    return isinstance(w, VALUE_CONTROLS) and not isinstance(w, QScrollBar)


def _scroll_area_for(widget: QWidget) -> QAbstractScrollArea | None:
    w = widget
    while w is not None:
        if isinstance(w, QAbstractScrollArea) and w.viewport() is not widget:
            return w
        if isinstance(w, QAbstractScrollArea):
            # the pointer is on the viewport itself: the area handles it
            return None
        w = w.parentWidget()
    return None


class WheelRouter(QObject):
    _busy = False

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Polish and isinstance(obj, FOCUSABLE_VALUE_CONTROLS) and not isinstance(obj, QScrollBar):
            if obj.focusPolicy() == Qt.WheelFocus:
                obj.setFocusPolicy(Qt.StrongFocus)
            return False
        if t != QEvent.Wheel or not isinstance(obj, QWidget):
            return False
        locked = _is_value_control(obj) and not obj.hasFocus()
        if _is_value_control(obj) and not locked:
            return False                      # the user clicked/tabbed into this input: let it change its own value
        area = _scroll_area_for(obj)
        vbar, hbar = (area.verticalScrollBar(), area.horizontalScrollBar()) if area is not None else (None, None)
        if area is None or (vbar.maximum() <= 0 and hbar.maximum() <= 0):
            return locked                     # nothing to scroll: an unfocused control must still not change
        if self._busy:
            return False
        # deliver to the viewport, which is what the scroll area listens to
        self._busy = True
        try:
            QApplication.sendEvent(area.viewport(), ev)
        finally:
            self._busy = False
        return True


_router: WheelRouter | None = None


def install_wheel_router() -> WheelRouter:
    global _router
    if _router is None:
        _router = WheelRouter(QApplication.instance())
        QApplication.instance().installEventFilter(_router)
    return _router
