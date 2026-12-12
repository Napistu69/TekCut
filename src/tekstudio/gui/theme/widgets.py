"""Glass-style building blocks: frosted panels, pill controls, sidebar buttons, title bar."""
from __future__ import annotations

from PySide6.QtCore import (Property, QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRectF, QSize, Qt, Signal)
from PySide6.QtGui import (QBrush, QColor, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import (QAbstractButton, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QStyle, QStyleOptionComboBox, QVBoxLayout, QWidget)

from .icons import draw_icon
from .brand import AppLogo
from .manager import css_color, manager


def mgr():
    return manager()


def polish(w: QWidget) -> None:
    """Re-apply the style sheet after changing a dynamic property such as variant or tone."""
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


def prop(w: QWidget, **kw) -> QWidget:
    for k, v in kw.items():
        w.setProperty(k, v)
    return w


class ShrinkLabel(QLabel):
    """A label that may be narrower than its text.

    Qt's own wrapped label asks for a roughly 2:1 box, which at big text sizes is wider than the window.
    This one asks for only a few characters of width and grows taller as it wraps instead."""

    def minimumSizeHint(self) -> QSize:
        base = super().minimumSizeHint()
        clip_ok = bool(self.property("chip") or self.property("clip_ok"))
        if not self.wordWrap() and not clip_ok:
            return base
        # wrapped text wraps; a one-line chip or small note is allowed to be clipped rather than push the page wider
        fm = QFontMetrics(self.font())
        return QSize(min(base.width(), fm.horizontalAdvance("mmmm" if clip_ok else "mmmmmm")), base.height())


def label(text: str = "", role: str | None = None, wrap: bool = False, chip: str | None = None) -> QLabel:
    lb = ShrinkLabel(text)
    if role:
        lb.setProperty("role", role)
    if chip:
        lb.setProperty("chip", chip)
        lb.setAlignment(Qt.AlignCenter)
        lb.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
    # Body text wraps by default so one long line can never push a page wider than its window.
    # Chips, headings and eyebrow captions stay on one line.
    lb.setWordWrap(wrap or (role in ("title", "caption", "dim", "faint", "mono") and not chip))
    if not lb.wordWrap():
        lb.setProperty("clip_ok", True)           # one-line headings/notes may be clipped instead of widening a narrow page
    return lb


class ShrinkButton(QPushButton):
    """Text button that can be narrower than its label (the end is cut) so it never forces a page wider.
    Layouts that wrap (FlowLayout) still give it its full width whenever there is room."""

    keep_full_text = False      # True: never narrower than the whole label (the link bar's buttons)

    def minimumSizeHint(self) -> QSize:
        base = super().sizeHint()
        if self.keep_full_text:
            return base
        fm = QFontMetrics(self.font())
        room = base.width() - fm.horizontalAdvance(self.text())          # padding around the text
        return QSize(min(base.width(), room + fm.horizontalAdvance("Wide…")), base.height())


def button(text: str = "", variant: str | None = None) -> QPushButton:
    b = ShrinkButton(text)
    b.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
    if variant:
        b.setProperty("variant", variant)
    b.setCursor(Qt.PointingHandCursor)
    return b


def _button_colour(btn: QPushButton) -> QColor:
    t = mgr().theme
    v = btn.property("variant")
    if not btn.isEnabled():
        return css_color(t.text_faint)
    if v == "primary":
        return QColor(t.action_text)
    if v == "danger":
        return QColor(t.danger)
    if v == "flat" and not btn.underMouse():
        return css_color(t.text_dim)
    return QColor(t.text)


class IconButton(QPushButton):
    """Round, icon-only button (variant="icon"). Paints one of our line icons so it follows the theme."""

    def __init__(self, icon_name: str, parent=None):
        super().__init__("", parent)
        self._icon = icon_name
        self.setFocusPolicy(Qt.TabFocus)

    def set_icon_name(self, name: str) -> None:
        self._icon = name
        self.update()

    def paintEvent(self, ev):
        super().paintEvent(ev)
        p = QPainter(self)
        isz = round(mgr().base_px * 1.3)
        draw_icon(p, self._icon, QRectF((self.width() - isz) / 2, (self.height() - isz) / 2, isz, isz), _button_colour(self), 1.7)
        p.end()


class IconTextButton(QPushButton):
    """Pill button with a line icon on the left of its label."""

    def __init__(self, icon_name: str, text: str, parent=None):
        super().__init__("", parent)
        self._icon, self._label = icon_name, text
        self.setFocusPolicy(Qt.TabFocus)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)   # Preferred (not Minimum) so it may shrink

    def setLabel(self, text: str):
        self._label = text
        self.updateGeometry()
        self.update()

    def _metrics(self):
        f = mgr().ui_font(1.0, 600 if self.property("variant") == "primary" else 500)
        isz = round(mgr().base_px * 1.2)
        return f, isz, QFontMetrics(f).horizontalAdvance(self._label)

    def sizeHint(self) -> QSize:
        _, isz, tw = self._metrics()
        k = mgr().base_px / 14
        return QSize(round(32 * min(k, 3.0)) + isz + 8 + tw, round(34 * k))

    keep_full_text = False      # True: never narrower than the whole label

    def minimumSizeHint(self) -> QSize:
        """Can shrink (the label is elided with '…', full text in the tooltip) instead of forcing the page wider."""
        f, isz, tw = self._metrics()
        k = mgr().base_px / 14
        short = tw if self.keep_full_text else min(tw, QFontMetrics(f).horizontalAdvance("Wide…"))
        return QSize(round(32 * min(k, 3.0)) + isz + 8 + short, round(34 * k))

    def paintEvent(self, ev):
        super().paintEvent(ev)
        f, isz, tw = self._metrics()
        col = _button_colour(self)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = mgr().base_px / 14
        room = max(0, self.width() - round(32 * min(k, 3.0)) - isz - 8)
        text = self._label if tw <= room else QFontMetrics(f).elidedText(self._label, Qt.ElideRight, room)
        tw = QFontMetrics(f).horizontalAdvance(text)
        if text != self._label and not self.toolTip():
            self.setToolTip(self._label)
        x = (self.width() - (isz + 8 + tw)) / 2
        draw_icon(p, self._icon, QRectF(x, (self.height() - isz) / 2, isz, isz), col, 1.8)
        p.setFont(f)
        p.setPen(col)
        p.drawText(QRectF(x + isz + 8, 0, tw + 6, self.height()), Qt.AlignVCenter | Qt.AlignLeft, text)
        p.end()


def ibutton(text: str, icon: str, variant: str | None = None) -> IconTextButton:
    b = IconTextButton(icon, text)
    if variant:
        b.setProperty("variant", variant)
    b.setCursor(Qt.PointingHandCursor)
    return b


def icon_only(icon: str, tip: str = "") -> IconButton:
    b = IconButton(icon)
    b.setProperty("variant", "icon")
    b.setCursor(Qt.PointingHandCursor)
    b.setToolTip(tip)
    return b


class ElidedLabel(QLabel):
    """One-line label for titles, paths and file names: cuts the text with '…' when short of room and shows
    all of it as a tooltip, so a long name can never make its page wider."""

    def __init__(self, text="", parent=None, mode=Qt.ElideRight):
        super().__init__(text, parent)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._full = text
        self._mode = mode

    def setText(self, text):
        self._full = text
        super().setText(text)
        self.setToolTip(text)

    def minimumSizeHint(self):
        return QSize(20, super().minimumSizeHint().height())

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setFont(self.font())
        p.setPen(self.palette().color(self.foregroundRole()))
        fm = QFontMetrics(self.font())
        p.drawText(self.rect(), int(self.alignment()) | Qt.AlignVCenter, fm.elidedText(self._full, self._mode, self.width()))
        p.end()


class GlassPanel(QFrame):
    """A frosted-glass rounded panel.

    kind="panel"   blurred window picture + tint + hairlines (main panels, modals)
    kind="sidebar" same, darker, no rounding
    kind="card"    light translucent overlay for cards that sit on a panel; glows on hover
    kind="field"   pill-shaped input bar
    """

    def __init__(self, kind: str = "panel", radius: int = 16, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.radius = radius
        self.underline = False       # Hermes-style gradient line under input bars
        self._hot = False
        self.setAttribute(Qt.WA_Hover, True)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setProperty("glass", True)
        self._margin = 3 if kind in ("card", "field") else 0
        if kind in ("card", "field"):
            self.setContentsMargins(0, 0, 0, 0)

    def set_hot(self, on: bool):
        self._hot = on
        self.update()

    def enterEvent(self, e):
        if self.kind in ("card", "field"):
            self._hot = True
            self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self.kind in ("card", "field"):
            self._hot = False
            self.update()
        super().leaveEvent(e)

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        m = self._margin
        rect = QRectF(self.rect()).adjusted(m + 0.5, m + 0.5, -m - 0.5, -m - 0.5)
        r = self.radius if self.kind != "sidebar" else 0
        path = QPainterPath()
        path.addRoundedRect(rect, r, r)
        win = self.window()
        bd = getattr(win, "backdrop", None)

        if self.kind in ("panel", "sidebar", "field", "card") and bd is not None:
            p.save()
            p.setClipPath(path)
            sx = bd.blur.width() / max(1, win.width())
            sy = bd.blur.height() / max(1, win.height())
            origin = self.mapTo(win, QPoint(0, 0))
            p.drawPixmap(QRectF(self.rect()), bd.blur, QRectF(origin.x() * sx, origin.y() * sy, self.width() * sx, self.height() * sy))
            p.restore()

        if self.kind == "panel":
            p.fillPath(path, css_color(t.panel_tint, t.panel_alpha / 255))
        elif self.kind == "sidebar":
            p.fillPath(path, css_color(t.sidebar_tint, t.sidebar_alpha / 255))
        elif self.kind == "field":
            p.fillPath(path, css_color(t.panel_tint, min(1.0, (t.panel_alpha + 25) / 255)))
        else:  # card: darker frosted base, then a light wash
            p.fillPath(path, css_color(t.panel_tint, 0.50))
            if t.glow_always:
                wash = css_color(t.border_hot)
                p.fillPath(path, QColor(wash.red(), wash.green(), wash.blue(), 20 if not self._hot else 32))
            else:
                p.fillPath(path, QColor(255, 255, 255, 12 if not self._hot else 20))

        if self.kind in ("panel", "field", "card") and bd is not None:  # frosted grain
            p.save()
            p.setClipPath(path)
            p.setOpacity(0.030)
            p.fillRect(self.rect(), QBrush(bd.grain))
            p.restore()

        # glow (outside edge) for cards and fields
        if self.kind in ("card", "field") and (t.glow_always or self._hot):
            base = css_color(t.border_hot)
            strength = 1.0 if self._hot else 0.55
            for i, a in enumerate((20, 34, 52)):
                gp = QPen(QColor(base.red(), base.green(), base.blue(), int(a * strength * 0.75)), 1.0 + (2 - i) * 1.4)
                p.setPen(gp)
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(rect.adjusted(-(2 - i) * 0.7, -(2 - i) * 0.7, (2 - i) * 0.7, (2 - i) * 0.7), r + (2 - i) * 0.7, r + (2 - i) * 0.7)

        # glossy sheen: a soft lighter band at the top that fades out
        if self.kind in ("panel", "field") and t.highlight:
            sheen = QLinearGradient(0, rect.top(), 0, rect.top() + min(rect.height(), 160))
            sheen.setColorAt(0, QColor(255, 255, 255, 22))
            sheen.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillPath(path, QBrush(sheen))

        # top hairline highlight
        if self.kind in ("panel", "field") and t.highlight:
            hg = QLinearGradient(rect.left(), 0, rect.right(), 0)
            hg.setColorAt(0, QColor(255, 255, 255, 0))
            hg.setColorAt(0.5, QColor(255, 255, 255, t.highlight))
            hg.setColorAt(1, QColor(255, 255, 255, 0))
            p.setPen(QPen(QBrush(hg), 1))
            p.drawLine(QPointF(rect.left() + r, rect.top() + 0.5), QPointF(rect.right() - r, rect.top() + 0.5))

        # border
        border = t.border_hot if (self._hot and self.kind in ("card", "field")) else t.border
        p.setPen(QPen(css_color(border), 1.0))
        p.setBrush(Qt.NoBrush)
        if self.kind == "sidebar":
            p.drawLine(QPointF(rect.right(), rect.top()), QPointF(rect.right(), rect.bottom()))
        else:
            p.drawPath(path)

        if self.underline:
            ug = QLinearGradient(rect.left() + r, 0, rect.right() - r, 0)
            ug.setColorAt(0, QColor(t.underline[0]))
            ug.setColorAt(0.55, QColor(t.underline[1]))
            ug.setColorAt(1, QColor(t.underline[2]))
            p.setPen(QPen(QBrush(ug), 2, Qt.SolidLine, Qt.RoundCap))
            y = rect.bottom() - 0.5
            p.drawLine(QPointF(rect.left() + r * 0.9, y), QPointF(rect.right() - r * 0.9, y))
        p.end()


class ThumbWidget(QWidget):
    """A rounded picture tile: a real image if set_pixmap() was given one, else a soft gradient stand-in."""

    def __init__(self, hue: int = 150, w: int = 124, h: int = 70, duration: str = "", audio: bool = False, parent=None,
                 cap: float = 2.5):
        super().__init__(parent)
        self.hue, self.duration, self.audio = hue, duration, audio
        self._w, self._h = w, h
        self.pixmap = None
        kk = min(mgr().base_px / 14, cap)          # capped: a huge thumbnail would crowd out the text
        self.setFixedSize(round(w * kk), round(h * kk))

    def set_pixmap(self, pm) -> None:
        self.pixmap = pm if pm is not None and not pm.isNull() else None
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 9, 9)
        p.setClipPath(path)
        if self.pixmap is not None:
            self._paint_picture(p, r)
        else:
            self._paint_placeholder(p, r)
        if self.duration:
            f = mgr().ui_font(0.74, 600)
            p.setFont(f)
            fm = QFontMetrics(f)
            tw = fm.horizontalAdvance(self.duration) + 10
            br = QRectF(r.right() - tw - 5, r.bottom() - fm.height() - 7, tw, fm.height() + 3)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 160))
            p.drawRoundedRect(br, 5, 5)
            p.setPen(QColor(255, 255, 255, 235))
            p.drawText(br, Qt.AlignCenter, self.duration)
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 36), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.end()

    def _paint_picture(self, p: QPainter, r: QRectF) -> None:
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        pm = self.pixmap
        sw, sh = pm.width(), pm.height()
        scale = max(r.width() / max(1, sw), r.height() / max(1, sh))
        cw, ch = r.width() / scale, r.height() / scale
        src = QRectF((sw - cw) / 2, (sh - ch) / 2, cw, ch)
        p.drawPixmap(r, pm, src)

    def _paint_placeholder(self, p: QPainter, r: QRectF) -> None:
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor.fromHsl(self.hue % 360, 150, 92))
        g.setColorAt(1, QColor.fromHsl((self.hue - 20) % 360, 130, 40))
        p.fillRect(r, QBrush(g))
        rg = QRadialGradient(QPointF(r.width() * 0.3, r.height() * 0.2), r.width() * 0.7)
        rg.setColorAt(0, QColor(255, 255, 255, 70))
        rg.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(r, QBrush(rg))
        p.fillRect(r, QColor(0, 0, 0, 40))
        # play badge
        c = r.center()
        rad = min(r.width(), r.height()) * 0.24
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 110))
        p.drawEllipse(c, rad, rad)
        draw_icon(p, "music" if self.audio else "play", QRectF(c.x() - rad * 0.62, c.y() - rad * 0.62, rad * 1.24, rad * 1.24),
                  QColor(255, 255, 255, 235), 2.0)


class KbdFocus:
    """Mixin: remembers whether focus arrived via the keyboard, so mouse clicks don't draw a focus ring."""
    _kbd = False

    def focusInEvent(self, e):
        self._kbd = e.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self._kbd = False
        super().focusOutEvent(e)

    def ring(self) -> bool:
        return self._kbd and self.hasFocus()


class SegmentedControl(KbdFocus, QWidget):
    """Pill-shaped segmented buttons. items = [(key, label), ...]."""
    changed = Signal(str)

    def __init__(self, items: list[tuple[str, str]], current: str | None = None, parent=None):
        super().__init__(parent)
        self.items = items
        self.current = current or items[0][0]
        self._hover = -1
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def _natural_widths(self):
        fm = QFontMetrics(mgr().ui_font(0.96, 500))
        pad = round(mgr().base_px * 1.35)
        return [fm.horizontalAdvance(lbl) + pad * 2 for _, lbl in self.items]

    def _floor(self) -> int:
        """Narrowest a segment may be squeezed to: about 6 text sizes wide, whatever its label says."""
        return round(mgr().base_px * 6)

    def _seg_widths(self, width: int | None = None):
        """Natural widths; when a single segment is wider than the whole control it is squeezed (its text is
        elided) down to the control's width, but never below the floor."""
        nat = self._natural_widths()
        if width is None:
            return nat
        limit = max(self._floor(), width - 8)
        return [min(w, limit) for w in nat]

    def sizeHint(self):
        return QSize(sum(self._seg_widths()) + 8, round(mgr().base_px * 2.45))

    def minimumSizeHint(self):
        # Never wider than the floor: when space is short the segments wrap onto more rows (stacked), and a
        # segment that is still too wide has its text elided.
        widths = self._natural_widths()
        return QSize(min(max(widths), self._floor()) + 8, round(mgr().base_px * 2.45))

    def _rows(self, width: int) -> list[list[int]]:
        rows, cur, used = [], [], 8
        for i, w in enumerate(self._seg_widths(width)):
            if cur and used + w > width:
                rows.append(cur)
                cur, used = [], 8
            cur.append(i)
            used += w
        rows.append(cur)
        return rows

    def _row_h(self) -> int:
        return round(mgr().base_px * 2.45)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return len(self._rows(width)) * self._row_h()

    def set_current(self, key: str, emit: bool = False):
        if key != self.current:
            self.current = key
            self.update()
            if emit:
                self.changed.emit(key)

    def _segments(self) -> list[tuple[int, QRectF]]:
        widths = self._seg_widths(self.width())
        rh = self._row_h()
        out = []
        for r, row in enumerate(self._rows(self.width())):
            x = 4.0
            for i in row:
                out.append((i, QRectF(x, r * rh + 4, widths[i], rh - 8)))
                x += widths[i]
        return out

    def _index_at(self, x: float, y: float = 0.0) -> int:
        for i, seg in self._segments():
            if seg.left() <= x < seg.right() and seg.top() - 4 <= y < seg.bottom() + 4:
                return i
        return -1

    def mouseMoveEvent(self, e):
        i = self._index_at(e.position().x(), e.position().y())
        if i != self._hover:
            self._hover = i
            self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self.update()

    def mousePressEvent(self, e):
        i = self._index_at(e.position().x(), e.position().y())
        if i >= 0 and e.button() == Qt.LeftButton:
            self.set_current(self.items[i][0], True)

    def keyPressEvent(self, e):
        keys = [k for k, _ in self.items]
        i = keys.index(self.current)
        if e.key() in (Qt.Key_Right, Qt.Key_Down) and i < len(keys) - 1:
            self.set_current(keys[i + 1], True)
        elif e.key() in (Qt.Key_Left, Qt.Key_Up) and i > 0:
            self.set_current(keys[i - 1], True)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        rh = self._row_h()
        f = mgr().ui_font(0.96, 500)
        segs = self._segments()
        rows = self._rows(self.width())
        for r, row in enumerate(rows):
            xs = [seg for i, seg in segs if i in row]
            if not xs:
                continue
            left = min(s.left() for s in xs) - 4
            right = max(s.right() for s in xs) + 4
            track = QRectF(left + 0.5, r * rh + 0.5, right - left - 1, rh - 1)
            p.setPen(QPen(css_color(t.field_border), 1))
            p.setBrush(css_color(t.field_bg))
            p.drawRoundedRect(track, rh / 2, rh / 2)
        for i, seg in segs:
            key, text = self.items[i]
            sel = key == self.current
            if sel:
                g = QLinearGradient(seg.topLeft(), seg.bottomLeft())
                g.setColorAt(0, css_color(t.select_bg, 1.25))
                g.setColorAt(1, css_color(t.select_bg, 0.9))
                p.setBrush(QBrush(g))
                p.setPen(QPen(css_color(t.border_hot, 0.9), 1))
                p.drawRoundedRect(seg, seg.height() / 2, seg.height() / 2)
            elif i == self._hover:
                p.setBrush(css_color(t.hover_bg))
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(seg, seg.height() / 2, seg.height() / 2)
            if self.ring() and sel:
                p.setPen(QPen(QColor(t.accent), 1.5))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(seg.adjusted(-1, -1, 1, 1), seg.height() / 2 + 1, seg.height() / 2 + 1)
            p.setFont(f)
            p.setPen(QColor(t.text) if sel else css_color(t.text_dim))
            shown = QFontMetrics(f).elidedText(text, Qt.ElideRight, max(1, int(seg.width() - mgr().base_px)))
            p.drawText(seg, Qt.AlignCenter, shown)
        p.end()


class ToggleSwitch(KbdFocus, QAbstractButton):
    def __init__(self, on: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(on)
        self.setCursor(Qt.PointingHandCursor)
        self._pos = 1.0 if on else 0.0
        self._anim = QPropertyAnimation(self, b"knob", self)
        self._anim.setDuration(130)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._animate)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def sizeHint(self):
        k = mgr().base_px / 14
        return QSize(round(42 * k), round(24 * k))

    def _animate(self, on):
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def _get(self):
        return self._pos

    def _set(self, v):
        self._pos = v
        self.update()

    knob = Property(float, _get, _set)

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        off, on = css_color(t.field_bg, 1.8), QColor(t.accent)
        k = self._pos
        col = QColor(int(off.red() + (on.red() - off.red()) * k), int(off.green() + (on.green() - off.green()) * k),
                     int(off.blue() + (on.blue() - off.blue()) * k), int(off.alpha() + (255 - off.alpha()) * k))
        p.setPen(QPen(css_color(t.field_border) if k < 0.5 else on, 1))
        p.setBrush(col)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 6
        x = r.left() + 3 + (r.width() - d - 6) * k
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t.accent_text) if k > 0.5 else QColor(235, 238, 240))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))
        if self.ring():
            p.setPen(QPen(QColor(t.accent), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), r.height() / 2, r.height() / 2)
        p.end()


class GlassCombo(QComboBox):
    """Combo box with our own chevron. It may be narrower than its longest entry (text is cut), so it never forces a page wider."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(6)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

    def paintEvent(self, ev):
        super().paintEvent(ev)
        t = mgr().theme
        p = QPainter(self)
        sz = mgr().base_px * 1.05
        draw_icon(p, "chevron_down", QRectF(self.width() - sz - 12, (self.height() - sz) / 2, sz, sz), css_color(t.text_dim), 2.0)
        p.end()


class FitCombo(GlassCombo):
    """A combo exactly as wide as the entry it shows, so that entry is never cut (TekPad). Long entries in the
    drop-down list are still shown in full in the list itself."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumContentsLength(1)
        self.currentTextChanged.connect(lambda _t: self.updateGeometry())

    def sizeHint(self) -> QSize:
        base = super().sizeHint()
        fm = self.fontMetrics()
        w = base.width() - fm.horizontalAdvance("x") + fm.horizontalAdvance(self.currentText() or "x")
        return QSize(w + round(mgr().base_px * 1.6), base.height())

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()


class NavButton(KbdFocus, QAbstractButton):
    """Sidebar / settings-nav entry: icon + label, optional count badge."""

    def __init__(self, icon: str, text: str, badge: str = "", compact: bool = False, parent=None):
        super().__init__(parent)
        self.icon_name, self.badge = icon, badge
        self.setText(text)
        self.setCheckable(True)
        self.setAutoExclusive(False)
        self.setCursor(Qt.PointingHandCursor)
        self.compact = compact
        self.icon_only_mode = False
        self.setAttribute(Qt.WA_Hover, True)
        self.setFocusPolicy(Qt.TabFocus)

    def set_icon_only(self, on: bool) -> None:
        """Icon-only nav (big text, narrow panel): the label is hidden, the full name lives in the tooltip."""
        if on == self.icon_only_mode:
            return
        self.icon_only_mode = on
        self.setToolTip(self.text() if on else "")
        self.update()

    def text_room(self) -> int:
        """Width the label area gets in the button's current size."""
        isz = round(mgr().base_px * 1.3)
        room = self.width() - 2 - (12 + isz + 11) - (8 if self.icon_only_mode else 12)
        if self.badge:
            fm = QFontMetrics(mgr().ui_font(0.78, 700))
            room -= max(fm.horizontalAdvance(self.badge) + 12, fm.height() + 4)
        return room

    def label_width(self) -> int:
        return QFontMetrics(mgr().ui_font(1.0, 600)).horizontalAdvance(self.text())

    def sizeHint(self):
        k = mgr().base_px / 14
        return QSize(150, round((34 if self.compact else 40) * k))

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 2, -1, -2)
        rad = 10
        if self.isChecked():
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            g.setColorAt(0, css_color(t.select_bg, 1.15))
            g.setColorAt(1, css_color(t.select_bg, 0.85))
            p.setBrush(QBrush(g))
            p.setPen(QPen(css_color(t.border), 1))
            p.drawRoundedRect(r, rad, rad)
        elif self.underMouse():
            p.setBrush(css_color(t.hover_bg))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(r, rad, rad)
        if self.ring():
            p.setPen(QPen(QColor(t.accent_fg), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, rad, rad)
        sel = self.isChecked()
        col = QColor(t.accent_fg) if (sel and not self.compact) else (QColor(t.text) if sel or self.underMouse() else css_color(t.text_dim))
        isz = round(mgr().base_px * 1.3)
        ix = r.center().x() - isz / 2 if self.icon_only_mode else r.left() + 12
        draw_icon(p, self.icon_name, QRectF(ix, r.center().y() - isz / 2, isz, isz), col, 1.7)
        p.setFont(mgr().ui_font(1.0, 600 if sel else 500))
        p.setPen(QColor(t.text) if sel else (QColor(t.text) if self.underMouse() else css_color(t.text_dim, 1.15)))
        if not self.icon_only_mode:
            # the same room text_room() reports (the layout tests check that room), so what they pass is what shows
            p.drawText(QRectF(r.left() + 12 + isz + 11, r.top(), self.text_room() + 2, r.height()),
                       Qt.AlignVCenter | Qt.AlignLeft, self.text())
        if self.badge:
            f = mgr().ui_font(0.78, 700)
            p.setFont(f)
            fm = QFontMetrics(f)
            bw = max(fm.horizontalAdvance(self.badge) + 12, fm.height() + 4)
            br = QRectF(r.right() - bw - 10, r.center().y() - (fm.height() + 2) / 2, bw, fm.height() + 2)
            p.setPen(Qt.NoPen)
            p.setBrush(css_color(t.accent_soft, 1.4))
            p.drawRoundedRect(br, br.height() / 2, br.height() / 2)
            p.setPen(QColor(t.accent_fg))
            p.drawText(br, Qt.AlignCenter, self.badge)
        p.end()


class CaptionButton(QAbstractButton):
    """Minimise / maximise / close glyph for the slim title bar."""

    def __init__(self, glyph: str, close: bool = False, parent=None):
        super().__init__(parent)
        self.glyph, self.is_close = glyph, close
        self.setAttribute(Qt.WA_Hover, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.ArrowCursor)

    def sizeHint(self):
        k = mgr().base_px / 14
        return QSize(round(46 * k), round(34 * k))

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        if self.underMouse():
            p.fillRect(self.rect(), QColor("#e81123") if self.is_close else css_color(t.hover_bg, 1.3))
        col = QColor(255, 255, 255) if (self.is_close and self.underMouse()) else css_color(t.text, 0.85)
        s = round(mgr().base_px * 0.95)
        c = self.rect().center()
        draw_icon(p, self.glyph, QRectF(c.x() - s / 2, c.y() - s / 2, s, s), col, 1.5)
        p.end()


class AppMark(QWidget):
    """The app's logo mark, drawn in code: a rounded gradient tile with one line icon (e.g. "download")."""

    def __init__(self, size: int = 20, glyph: str = "grid", parent=None):
        super().__init__(parent)
        self._s = size
        self.glyph = glyph
        k = mgr().base_px / 14
        self.setFixedSize(round(size * k), round(size * k))

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(t.action_hover))
        g.setColorAt(1, QColor(t.accent))
        p.setBrush(QBrush(g))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(r, r.width() * 0.28, r.width() * 0.28)
        draw_icon(p, self.glyph, r.adjusted(r.width() * 0.17, r.width() * 0.17, -r.width() * 0.17, -r.width() * 0.17),
                  QColor(t.action_text), 2.3)
        p.end()


TITLE_BAR_PX = 34      # the TekTribe slim title bar: 34 px at 100 % text size, scaled with the text


def title_bar_height() -> int:
    return round(TITLE_BAR_PX * mgr().base_px / 13)


class TitleBar(QWidget):
    """Slim custom title bar: logo + name on the left, minimise / maximise / close on the right. Drag to move."""

    def __init__(self, title: str, glyph: str = "grid", parent=None, logo_path=None, split_prefix: str = ""):
        """logo_path: the app's own icon image for the small logo (falls back to the drawn mark).
        split_prefix: e.g. "Tek" shows the title in two colours split after that prefix (TekDex style)."""
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 0, 0)
        lay.setSpacing(9)
        logo = AppLogo(logo_path, 18) if logo_path else None
        if logo is not None and logo.has_image():
            lay.addWidget(logo)
        else:
            lay.addWidget(AppMark(18, glyph))
        if split_prefix:
            from .brand import SplitTitle
            self.title = SplitTitle.from_name(title, split_prefix)
        else:
            self.title = QLabel(title)
            self.title.setProperty("role", "dim")
        lay.addWidget(self.title)
        lay.addStretch(1)
        self.btn_min = CaptionButton("min")
        self.btn_max = CaptionButton("max")
        self.btn_close = CaptionButton("close", close=True)
        for b in (self.btn_min, self.btn_max, self.btn_close):
            lay.addWidget(b)
        self.btn_min.clicked.connect(lambda: self.window().showMinimized())
        self.btn_max.clicked.connect(self.toggle_max)
        self.btn_close.clicked.connect(lambda: self.window().close())
        self.setFixedHeight(title_bar_height())

    def toggle_max(self):
        w = self.window()
        w.showNormal() if w.isMaximized() else w.showMaximized()

    def sync_state(self):
        self.btn_max.glyph = "restore" if self.window().isMaximized() else "max"
        self.btn_max.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            h = self.window().windowHandle()
            if h is not None:
                h.startSystemMove()
                e.accept()
                return
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.toggle_max()
