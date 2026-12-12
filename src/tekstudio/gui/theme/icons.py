"""Line icons drawn with QPainter, so they stay razor sharp at any scaling and need no image files."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


def _line(p, x1, y1, x2, y2):
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _poly(p, pts, close=False):
    path = QPainterPath(QPointF(*pts[0]))
    for pt in pts[1:]:
        path.lineTo(QPointF(*pt))
    if close:
        path.closeSubpath()
    p.drawPath(path)


def _rrect(p, x, y, w, h, r):
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def _gear(p):
    path = QPainterPath()
    n = 8
    first = True        # QPainterPath.isEmpty() stays True after a lone moveTo, so it can't be the test
    for i in range(n * 2):
        a = math.pi * 2 * i / (n * 2) - math.pi / 2
        r = 9.4 if i % 2 == 0 else 7.2
        a1, a2 = a - 0.16, a + 0.16
        for aa in (a1, a2):
            pt = QPointF(12 + r * math.cos(aa), 12 + r * math.sin(aa))
            if first:
                path.moveTo(pt)
                first = False
            else:
                path.lineTo(pt)
    path.closeSubpath()
    p.drawPath(path)
    p.drawEllipse(QPointF(12, 12), 3.1, 3.1)


def _download(p):
    _line(p, 12, 3.5, 12, 14.5)
    _poly(p, [(7.5, 10.5), (12, 15), (16.5, 10.5)])
    _poly(p, [(4.5, 15.5), (4.5, 19.5), (19.5, 19.5), (19.5, 15.5)])


def _queue(p):
    for y in (6, 12, 18):
        _line(p, 8.5, y, 20, y)
    for y in (6, 12, 18):
        p.drawEllipse(QPointF(4.4, y), 0.6, 0.6)


def _history(p):
    p.drawArc(QRectF(3.5, 3.5, 17, 17), 40 * 16, 290 * 16)
    _poly(p, [(3.2, 3.8), (4.2, 8.6), (9, 7.6)])
    _poly(p, [(12, 7.5), (12, 12), (15.2, 14)])


def _info(p):
    p.drawEllipse(QPointF(12, 12), 9, 9)
    _line(p, 12, 11, 12, 16.5)
    p.drawPoint(QPointF(12, 7.7))


def _paste(p):
    _rrect(p, 5, 5, 14, 16, 2.4)
    _rrect(p, 8.6, 2.6, 6.8, 4.4, 1.6)
    _line(p, 8.6, 12, 15.4, 12)
    _line(p, 8.6, 15.6, 13, 15.6)


def _folder(p):
    _poly(p, [(3.5, 7), (3.5, 18.5), (20.5, 18.5), (20.5, 9), (11, 9), (9.4, 6.5), (3.5, 6.5)], True)


def _pause(p):
    _line(p, 8.5, 5.5, 8.5, 18.5)
    _line(p, 15.5, 5.5, 15.5, 18.5)


def _play(p):
    _poly(p, [(8, 5.2), (18.5, 12), (8, 18.8)], True)


def _close(p):
    _line(p, 6, 6, 18, 18)
    _line(p, 18, 6, 6, 18)


def _check(p):
    _poly(p, [(5, 12.5), (10, 17.5), (19.5, 7)])


def _chev_down(p):
    _poly(p, [(6, 9.5), (12, 15.5), (18, 9.5)])


def _chev_up(p):
    _poly(p, [(6.5, 14.5), (12, 9), (17.5, 14.5)])


def _chev_right(p):
    _poly(p, [(9.5, 6), (15.5, 12), (9.5, 18)])


def _search(p):
    p.drawEllipse(QPointF(10.5, 10.5), 6.2, 6.2)
    _line(p, 15.2, 15.2, 20, 20)


def _retry(p):
    p.drawArc(QRectF(4, 4, 16, 16), 30 * 16, 300 * 16)
    _poly(p, [(14.2, 3.6), (19.4, 5.2), (17.6, 10.2)])


def _trash(p):
    _line(p, 4.5, 6.5, 19.5, 6.5)
    _poly(p, [(6.5, 6.5), (7.4, 20), (16.6, 20), (17.5, 6.5)])
    _poly(p, [(9.5, 6.5), (9.5, 4), (14.5, 4), (14.5, 6.5)])


def _bolt(p):
    _poly(p, [(13.5, 3), (6, 13.5), (11.5, 13.5), (10.5, 21), (18, 10), (12.5, 10)], True)


def _palette(p):
    path = QPainterPath(QPointF(12, 3.5))
    path.cubicTo(QPointF(5.5, 3.5), QPointF(3.2, 8.5), QPointF(4, 13))
    path.cubicTo(QPointF(5, 18.5), QPointF(10, 21), QPointF(13, 20.5))
    path.cubicTo(QPointF(15.5, 20), QPointF(14.5, 17), QPointF(16.5, 16.2))
    path.cubicTo(QPointF(19, 15.2), QPointF(21, 15), QPointF(20.8, 11.5))
    path.cubicTo(QPointF(20.4, 6.5), QPointF(16.5, 3.5), QPointF(12, 3.5))
    p.drawPath(path)
    for (x, y) in ((8, 9.5), (12, 7.5), (16.2, 9.6)):
        p.drawEllipse(QPointF(x, y), 0.9, 0.9)


def _sliders(p):
    for y, x in ((7, 9), (12, 15), (17, 8)):
        _line(p, 4, y, 20, y)
        p.save()
        p.setBrush(p.pen().color().darker(300))
        p.drawEllipse(QPointF(x, y), 2.4, 2.4)
        p.restore()


def _network(p):
    p.drawEllipse(QPointF(12, 12), 9, 9)
    p.drawEllipse(QPointF(12, 12), 3.8, 9)
    _line(p, 3, 12, 21, 12)


def _film(p):
    _rrect(p, 3.5, 5, 17, 14, 2.4)
    _line(p, 8, 5, 8, 19)
    _line(p, 16, 5, 16, 19)
    for y in (9, 15):
        _line(p, 3.5, y, 8, y)
        _line(p, 16, y, 20.5, y)


def _music(p):
    _poly(p, [(9, 17.5), (9, 5.5), (19, 3.5), (19, 15.5)])
    p.drawEllipse(QPointF(6.6, 17.6), 2.4, 2.4)
    p.drawEllipse(QPointF(16.6, 15.6), 2.4, 2.4)


def _link(p):
    _rrect(p, 3.5, 9, 9, 6, 3)
    _rrect(p, 11.5, 9, 9, 6, 3)
    _line(p, 9, 12, 15, 12)


def _user(p):
    p.drawEllipse(QPointF(12, 8.2), 3.8, 3.8)
    p.drawArc(QRectF(4.5, 13, 15, 15), 30 * 16, 120 * 16)


def _grid(p):
    for x in (4, 13):
        for y in (4, 13):
            _rrect(p, x, y, 7, 7, 1.8)


def _plus(p):
    _line(p, 12, 5.5, 12, 18.5)
    _line(p, 5.5, 12, 18.5, 12)


def _min(p):
    _line(p, 6, 12.5, 18, 12.5)


def _max(p):
    _rrect(p, 6.2, 6.2, 11.6, 11.6, 1.2)


def _restore(p):
    _rrect(p, 5.5, 8.5, 9.5, 9.5, 1.2)
    _poly(p, [(9, 8.5), (9, 5.5), (18.5, 5.5), (18.5, 15), (15, 15)])


def _heart(p):  # tiny "star" used for the Smart presets group
    path = QPainterPath()
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = 9 if i % 2 == 0 else 4
        pt = QPointF(12 + r * math.cos(a), 12.5 + r * math.sin(a))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    p.drawPath(path)



def _home(p):
    _poly(p, [(4, 12), (12, 4.5), (20, 12)])
    _poly(p, [(7, 11.5), (7, 19.5), (17, 19.5), (17, 11.5)])
    _rrect(p, 10.2, 13.5, 3.6, 6, 0.8)


def _tabs(p):
    _rrect(p, 4, 5, 16, 5.2, 1.4)
    _rrect(p, 4, 11.4, 16, 5.2, 1.4)
    _line(p, 7, 7.6, 17, 7.6)
    _line(p, 7, 14, 14, 14)


def _money(p):
    p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
    _line(p, 12, 7.2, 12, 16.8)
    _poly(p, [(9.2, 9.6), (12, 7.8), (14.8, 9.6)])
    _poly(p, [(9.2, 14.4), (12, 16.2), (14.8, 14.4)])


def _invoice(p):
    _rrect(p, 5.5, 3.5, 13, 17, 1.8)
    for y in (8, 11.2, 14.4):
        _line(p, 8, y, 16, y)


def _bill(p):
    _rrect(p, 4.5, 4.5, 15, 15, 2)
    _line(p, 8, 9, 16, 9)
    _line(p, 8, 12.5, 14, 12.5)
    _line(p, 8, 16, 12.5, 16)


def _report(p):
    _line(p, 5, 19, 19, 19)
    _line(p, 5, 19, 5, 5)
    _poly(p, [(7.5, 15), (11, 11.5), (13.5, 13.5), (18, 7.5)])


def _save(p):
    _poly(p, [(5, 4.5), (15.5, 4.5), (19, 8), (19, 19.5), (5, 19.5)], True)
    _rrect(p, 8, 4.5, 7, 5, 1)
    _rrect(p, 7.5, 12.5, 9, 7, 1.2)


def _backup(p):
    _rrect(p, 4.5, 7, 15, 12.5, 2)
    _poly(p, [(8, 7), (8, 4.5), (16, 4.5), (16, 7)])
    _line(p, 12, 11, 12, 16)
    _poly(p, [(9.5, 13.5), (12, 11), (14.5, 13.5)])


def _open(p):
    _folder(p)
    _line(p, 12, 12, 12, 17.5)
    _poly(p, [(9.5, 15), (12, 17.5), (14.5, 15)])

def _shift(p):  # two opposed arrows: "change format"
    _line(p, 4.5, 8.5, 18.5, 8.5)
    _poly(p, [(15, 5), (18.5, 8.5), (15, 12)])
    _line(p, 19.5, 15.5, 5.5, 15.5)
    _poly(p, [(9, 12), (5.5, 15.5), (9, 19)])


def _tag(p):
    _poly(p, [(4, 4), (12, 4), (20.5, 12.5), (12.5, 20.5), (4, 12)], close=True)
    p.drawEllipse(QPointF(8.5, 8.5), 1.4, 1.4)


def _logo(p):
    _grid(p)


def _cut(p):  # scissors
    p.drawEllipse(QPointF(7, 17), 2.8, 2.8)
    p.drawEllipse(QPointF(17, 17), 2.8, 2.8)
    _line(p, 9, 15, 17.5, 4)
    _line(p, 15, 15, 6.5, 4)


def _split(p):
    _line(p, 12, 3.5, 12, 20.5)
    _rrect(p, 3.5, 8, 6, 8, 1.4)
    _rrect(p, 14.5, 8, 6, 8, 1.4)


def _undo(p):
    _poly(p, [(8.5, 5), (4.5, 9), (8.5, 13)])
    path = QPainterPath(QPointF(4.5, 9))
    path.cubicTo(QPointF(12, 9), QPointF(19.5, 9), QPointF(19.5, 14.5))
    path.cubicTo(QPointF(19.5, 18), QPointF(16.5, 19.5), QPointF(13, 19.5))
    p.drawPath(path)


def _redo(p):
    p.save()
    p.translate(24, 0)
    p.scale(-1, 1)
    _undo(p)
    p.restore()


def _step_back(p):
    _line(p, 6, 6, 6, 18)
    _poly(p, [(18, 6), (9, 12), (18, 18)], True)


def _step_fwd(p):
    _line(p, 18, 6, 18, 18)
    _poly(p, [(6, 6), (15, 12), (6, 18)], True)


def _mark_in(p):
    _poly(p, [(10, 4.5), (6, 4.5), (6, 19.5), (10, 19.5)])
    _line(p, 10, 12, 19, 12)
    _poly(p, [(15.5, 8.5), (19, 12), (15.5, 15.5)])


def _mark_out(p):
    _poly(p, [(14, 4.5), (18, 4.5), (18, 19.5), (14, 19.5)])
    _line(p, 5, 12, 14, 12)
    _poly(p, [(10.5, 8.5), (14, 12), (10.5, 15.5)])


def _volume(p):
    _poly(p, [(4, 9.5), (8, 9.5), (12.5, 5.5), (12.5, 18.5), (8, 14.5), (4, 14.5)], True)
    path = QPainterPath(QPointF(16, 8.5))
    path.quadTo(QPointF(18.5, 12), QPointF(16, 15.5))
    p.drawPath(path)


def _mute(p):
    _poly(p, [(4, 9.5), (8, 9.5), (12.5, 5.5), (12.5, 18.5), (8, 14.5), (4, 14.5)], True)
    _line(p, 15.5, 9.5, 20, 14.5)
    _line(p, 20, 9.5, 15.5, 14.5)


def _export(p):
    _poly(p, [(5, 13), (5, 19.5), (19, 19.5), (19, 13)])
    _line(p, 12, 4, 12, 15)
    _poly(p, [(8, 8), (12, 4), (16, 8)])


def _log(p):
    _rrect(p, 5, 3.5, 14, 17, 1.8)
    for y in (8, 11.5, 15):
        _line(p, 8, y, 16, y)


def _filmstrip(p):
    _rrect(p, 3.5, 5, 17, 14, 2)
    _line(p, 7.5, 5, 7.5, 19)
    _line(p, 16.5, 5, 16.5, 19)
    for y in (8, 12, 16):
        _line(p, 4.8, y, 6.2, y)
        _line(p, 17.8, y, 19.2, y)


ICONS = {
    "cut": _cut, "split": _split, "undo": _undo, "redo": _redo, "step_back": _step_back, "step_fwd": _step_fwd,
    "mark_in": _mark_in, "mark_out": _mark_out, "volume": _volume, "mute": _mute, "export": _export, "log": _log,
    "filmstrip": _filmstrip,
    "download": _download, "queue": _queue, "history": _history, "settings": _gear, "info": _info, "paste": _paste,
    "folder": _folder, "pause": _pause, "play": _play, "close": _close, "check": _check, "chevron_down": _chev_down, "chevron_up": _chev_up,
    "chevron_right": _chev_right, "search": _search, "retry": _retry, "trash": _trash, "bolt": _bolt,
    "palette": _palette, "sliders": _sliders, "network": _network, "film": _film, "music": _music, "link": _link,
    "user": _user, "grid": _grid, "min": _min, "plus": _plus, "max": _max, "restore": _restore, "star": _heart,
    "home": _home, "tabs": _tabs, "money": _money, "invoice": _invoice, "bill": _bill, "report": _report,
    "save": _save, "backup": _backup, "open": _open, "shift": _shift, "tag": _tag,
}


def draw_icon(p: QPainter, name: str, rect: QRectF, color: QColor, weight: float = 1.7) -> None:
    """Draw icon `name` fitted into `rect`. Icons live on a 24x24 grid; `weight` is the stroke in grid units."""
    fn = ICONS[name]
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    s = min(rect.width(), rect.height()) / 24.0
    p.translate(rect.center().x() - 12 * s, rect.center().y() - 12 * s)
    p.scale(s, s)
    pen = QPen(color, weight, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    fn(p)
    p.restore()


def icon_pixmap(name: str, color: QColor | str, size: int, dpr: float = 1.0, weight: float = 1.7) -> QPixmap:
    px = QPixmap(int(size * dpr), int(size * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.transparent)
    p = QPainter(px)
    draw_icon(p, name, QRectF(0, 0, size, size), QColor(color), weight)
    p.end()
    return px


def make_icon(name: str, color: QColor | str, size: int = 18, dpr: float = 2.0, weight: float = 1.7) -> QIcon:
    return QIcon(icon_pixmap(name, color, size, dpr, weight))
