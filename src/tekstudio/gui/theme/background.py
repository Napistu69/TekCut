"""Procedural window backgrounds (no photos, nothing copyrighted) and the frosted copy used behind glass panels."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)

from .palette import Theme


@dataclass
class Backdrop:
    sharp: QPixmap      # what you see between the panels
    blur: QPixmap       # the frosted version the panels show through
    grain: QPixmap      # small tile of fine noise laid over glass


_grain_cache: dict[int, QPixmap] = {}


def grain_tile(dpr: float) -> QPixmap:
    """A 192px tile of soft monochrome noise, drawn with low opacity on glass to make it look frosted."""
    key = int(dpr * 100)
    if key in _grain_cache:
        return _grain_cache[key]
    n = 192
    rng = random.Random(7)
    img = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
    raw = bytearray(n * n * 4)
    for i in range(n * n):
        v = rng.randrange(256)
        a = 255
        raw[i * 4:i * 4 + 4] = bytes((v, v, v, a))
    img = QImage(bytes(raw), n, n, n * 4, QImage.Format_ARGB32_Premultiplied).copy()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    _grain_cache[key] = pm
    return pm


def _soft_scene(theme: Theme, w: int, h: int, picture: bool) -> QImage:
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(theme.base_top))
    g.setColorAt(1, QColor(theme.base_bottom))
    p.fillRect(0, 0, w, h, QBrush(g))
    if not picture:
        p.end()
        return img

    # soft pools of light
    for (cx, cy, r, colour, alpha) in theme.glows:
        rad = r * max(w, h)
        rg = QRadialGradient(QPointF(cx * w, cy * h), rad)
        c = QColor(colour)
        c.setAlpha(alpha)
        rg.setColorAt(0, c)
        c2 = QColor(colour)
        c2.setAlpha(0)
        rg.setColorAt(1, c2)
        p.fillRect(0, 0, w, h, QBrush(rg))

    # flowing ribbons, like long-exposure light trails
    c1, c2 = QColor(theme.ribbon[0]), QColor(theme.ribbon[1])
    for i in range(7):
        t = i / 6
        y0 = h * (0.62 + 0.04 * i)
        amp = h * (0.16 - 0.012 * i)
        path = QPainterPath(QPointF(-0.05 * w, y0 + amp * 0.2))
        path.cubicTo(QPointF(w * 0.25, y0 - amp * 1.6), QPointF(w * 0.55, y0 + amp * 1.4), QPointF(1.05 * w, y0 - amp * 0.7))
        stroke_w = h * (0.010 + 0.006 * math.sin(i * 1.3) ** 2)
        grad = QLinearGradient(0, 0, w, 0)
        a = QColor(c1)
        a.setAlpha(int(26 + 20 * (1 - t)))
        b = QColor(c2)
        b.setAlpha(int(10 + 24 * t))
        z = QColor(c2)
        z.setAlpha(0)
        grad.setColorAt(0, z)
        grad.setColorAt(0.35, a)
        grad.setColorAt(0.75, b)
        grad.setColorAt(1, z)
        p.setPen(QPen(QBrush(grad), stroke_w, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

    # big dark dunes at the bottom for depth
    for i, (shade, base_y, amp) in enumerate(((0, 0.80, 0.07), (0, 0.90, 0.05))):
        dune = QPainterPath(QPointF(0, h))
        dune.lineTo(0, h * base_y)
        dune.cubicTo(QPointF(w * 0.3, h * (base_y - amp)), QPointF(w * 0.6, h * (base_y + amp)), QPointF(w, h * (base_y - amp * 0.5)))
        dune.lineTo(w, h)
        dune.closeSubpath()
        col = QColor(theme.base_bottom)
        col.setAlpha(150 + 40 * i)
        p.fillPath(dune, col)
    p.end()
    return img


def _crisp_details(p: QPainter, theme: Theme, w: int, h: int, dpr: float) -> None:
    """Sharp details that frosted panels will blur away: silk lines and bokeh discs. This is what makes the glass visible."""
    rng = random.Random(11)
    c1, c2 = QColor(theme.ribbon[0]), QColor(theme.ribbon[1])
    for i in range(46):
        t = i / 45
        y0 = h * (0.50 + 0.36 * t)
        amp = h * (0.17 - 0.10 * t)
        off = rng.uniform(-0.02, 0.02) * h
        path = QPainterPath(QPointF(-0.05 * w, y0 + amp * 0.2 + off))
        path.cubicTo(QPointF(w * 0.25, y0 - amp * 1.6 + off), QPointF(w * 0.55, y0 + amp * 1.4 + off * 2), QPointF(1.05 * w, y0 - amp * 0.7 + off))
        grad = QLinearGradient(0, 0, w, 0)
        a = QColor(c1)
        a.setAlpha(int(rng.uniform(30, 90)))
        b = QColor(c2)
        b.setAlpha(int(rng.uniform(20, 70)))
        z = QColor(c2)
        z.setAlpha(0)
        grad.setColorAt(0, z)
        grad.setColorAt(0.3, a)
        grad.setColorAt(0.8, b)
        grad.setColorAt(1, z)
        p.setPen(QPen(QBrush(grad), max(1.0, dpr) * rng.choice((1.0, 1.0, 1.5))))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
    for i in range(9):
        r = rng.uniform(0.012, 0.05) * h
        x, y = rng.uniform(0.05, 0.95) * w, rng.uniform(0.05, 0.9) * h
        col = QColor(rng.choice((c1, c2)))
        col.setAlpha(int(rng.uniform(10, 26)))
        p.setPen(QPen(QColor(255, 255, 255, int(rng.uniform(10, 26))), max(1.0, dpr)))
        p.setBrush(col)
        p.drawEllipse(QPointF(x, y), r, r)


def make_backdrop(theme: Theme, width: int, height: int, dpr: float = 1.0, picture: bool = True, dim: int = 55) -> Backdrop:
    """width/height are logical pixels; the pixmaps are rendered at width*dpr x height*dpr so 4K stays sharp."""
    pw, ph = max(1, int(width * dpr)), max(1, int(height * dpr))
    small = _soft_scene(theme, max(64, pw // 4), max(36, ph // 4), picture)
    sharp_img = small.scaled(pw, ph, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    p = QPainter(sharp_img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    if picture and theme.texture == "diagonal":
        pen = QPen(QColor(255, 255, 255, 9), max(1.0, dpr))
        p.setPen(pen)
        step = int(18 * dpr)
        for x in range(-ph, pw, step):
            p.drawLine(x, ph, x + ph, 0)
    if picture:
        _crisp_details(p, theme, pw, ph, dpr)
    # dimming + vignette
    if picture and dim > 0:
        p.fillRect(0, 0, pw, ph, QColor(0, 0, 0, int(dim * 1.7)))
    vg = QRadialGradient(QPointF(pw / 2, ph / 2), max(pw, ph) * 0.75)
    vg.setColorAt(0.55, QColor(0, 0, 0, 0))
    vg.setColorAt(1.0, QColor(0, 0, 0, 120 if picture else 70))
    p.fillRect(0, 0, pw, ph, QBrush(vg))
    p.end()

    tiny = sharp_img.scaled(max(8, pw // 24), max(8, ph // 24), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    blur_img = tiny.scaled(pw, ph, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

    sharp, blur = QPixmap.fromImage(sharp_img), QPixmap.fromImage(blur_img)
    sharp.setDevicePixelRatio(dpr)
    blur.setDevicePixelRatio(dpr)
    return Backdrop(sharp, blur, grain_tile(dpr))


def mica_backdrop(theme: Theme, width: int, height: int, dpr: float = 1.0) -> Backdrop:
    """Backdrop for Windows 11 Mica: a see-through wash of the theme's base colour, so the system material
    shows through while panels keep their tint and the text keeps its contrast."""
    pw, ph = max(1, int(width * dpr)), max(1, int(height * dpr))
    img = QImage(pw, ph, QImage.Format_ARGB32_Premultiplied)
    base = QColor(theme.base)
    base.setAlpha(150)
    img.fill(base)
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    return Backdrop(pm, pm, grain_tile(dpr))
