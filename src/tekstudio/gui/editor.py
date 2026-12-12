"""The Quick Cut screen: source monitor, timeline with keyframe ticks, segment list, and the export/reframe panel.

Widgets hold no state of their own. Everything (project, media info, keyframes, playhead, export progress) lives
on the window, because a look change rebuilds every widget; refresh() repaints from the window's state."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QHBoxLayout, QProgressBar, QScrollArea, QSizePolicy, QSlider, QVBoxLayout, QWidget)

from ..core import compiler
from ..core.ffmpeg_runner import encoder_label
from ..core.media import fmt_time
from ..core.presets import PRESETS
from . import parts
from .parts import LabeledToggle, fit_combo, flow_box
from .theme.icons import draw_icon
from .theme.layout import pad, px
from .theme.manager import css_color, manager
from .theme.widgets import GlassPanel, SegmentedControl, ToggleSwitch, button, ibutton, icon_only, label

ASPECT_ITEMS = [("source", "Source"), ("16:9", "16:9"), ("9:16", "9:16"), ("1:1", "1:1"), ("4:5", "4:5")]
FIT_ITEMS = [("fill", "Fill (Crop)"), ("blur_bg", "Blurred Background"), ("bars", "Fit with Bars")]
PRESET_KEYS = list(PRESETS)
parts.SHORT_LABELS.update({p.label: p.short for p in PRESETS.values()})
parts.SHORT_LABELS.update({"Blurred Background": "Blurred", "Fit with Bars": "Bars"})

LOSSLESS_GREEN = ("#2FBF71", "#04150B")
REENCODE_AMBER = ("#F0B429", "#1C1302")


def bar_button(text: str, icon: str | None = None, variant: str | None = None, cb=None, tip: str = ""):
    b = ibutton(text, icon, variant) if icon else button(text, variant)
    b.keep_full_text = True
    if tip:
        b.setToolTip(tip)
    if cb is not None:
        b.clicked.connect(lambda _=False: cb())
    return b


def tool(icon: str, tip: str, cb) -> QWidget:
    b = icon_only(icon, tip)
    b.setAccessibleName(tip)
    b.clicked.connect(lambda _=False: cb())
    return b


def card(title: str = "", kind: str = "card") -> tuple[GlassPanel, QVBoxLayout]:
    c = GlassPanel(kind, 14)
    v = QVBoxLayout(c)
    v.setContentsMargins(pad(14), pad(12), pad(14), pad(12))
    v.setSpacing(px(8))
    if title:
        v.addWidget(label(title, "eyebrow"))
    return c, v


# ------------------------------------------------------------------------------------------------ pill badge
class Pill(QWidget):
    """Rounded status pill painted in fixed signal colours (green = lossless, amber = re-encode)."""

    def __init__(self, text: str, colours: tuple[str, str], parent=None):
        super().__init__(parent)
        self.text, self.colours = text, colours
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setAccessibleName(text)

    def _font(self) -> QFont:
        return manager().ui_font(0.92, 700)

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self._font())
        return QSize(fm.horizontalAdvance(self.text) + fm.height() * 2 + px(8), round(fm.height() * 1.75))

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bg, fg = (QColor(c) for c in self.colours)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(bg.lighter(125), 1))
        p.setBrush(bg)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        fm = QFontMetrics(self._font())
        dot = fm.height() * 0.42
        cx = r.left() + fm.height() * 0.75
        p.setBrush(fg)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, r.center().y()), dot / 2, dot / 2)
        p.setPen(fg)
        p.setFont(self._font())
        p.drawText(r.adjusted(fm.height() * 1.25, 0, -fm.height() * 0.6, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text)
        p.end()


# ------------------------------------------------------------------------------------------------ monitor
class VideoView(QWidget):
    """Draws the current video frame (from QVideoSink) or the poster frame, with a guide for the chosen shape.

    Painting the frame ourselves (instead of a native QVideoWidget surface) keeps it inside the glass look, lets
    us draw the reframe guide on top, and makes the window screenshot-able for tests."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setMinimumSize(px(320), px(180))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName("Video preview")

    def picture_rect(self, img_w: int, img_h: int) -> QRectF:
        r = QRectF(self.rect()).adjusted(px(6), px(6), -px(6), -px(6))
        if img_w <= 0 or img_h <= 0:
            return r
        k = min(r.width() / img_w, r.height() / img_h)
        w, h = img_w * k, img_h * k
        return QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h)

    def output_shape(self):
        """(aspect, fit) the export will produce, or None when the picture keeps its own shape."""
        proj = self.win.project
        if proj is None:
            return None
        preset = PRESETS.get(proj.preset)
        if preset is not None and preset.kind == "audio":
            return None
        aspect = (preset.forced_aspect if preset else None) or proj.aspect
        if aspect == "source" or aspect not in compiler.ASPECT_RATIOS:
            return None
        return aspect, proj.fit

    def paintEvent(self, ev):
        t = manager().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        outer = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(css_color(t.border), 1))
        p.setBrush(QColor(0, 0, 0, 150))
        p.drawRoundedRect(outer, px(10), px(10))
        img = self.win.current_frame()
        info = self.win.media
        if img is None or img.isNull():
            self._empty(p, outer, t)
            p.end()
            return
        dw, dh = (info.display_size if info and info.has_video else (img.width(), img.height()))
        dw, dh = dw or img.width(), dh or img.height()
        shape = self.output_shape()
        if shape is None:
            p.drawImage(self.picture_rect(dw, dh), img)
            p.end()
            return
        aspect, fit = shape
        a, b = compiler.ASPECT_RATIOS[aspect]
        if fit == "fill":
            pr = self.picture_rect(dw, dh)
            p.drawImage(pr, img)
            self._fill_guide(p, pr, a / b, aspect, t)
        else:
            frame = self.picture_rect(a * 1000, b * 1000)
            self._fitted(p, frame, img, fit)
            self._tag(p, frame, f"{aspect} · {dict(FIT_ITEMS)[fit]}", t)
        p.end()

    def _fitted(self, p, frame: QRectF, img, fit: str):
        """What the export really looks like: blurred cover (or bar colour) behind the whole picture."""
        p.save()
        p.setClipRect(frame)
        iw, ih = img.width(), img.height()
        if fit == "blur_bg":
            k = max(frame.width() / iw, frame.height() / ih)
            cover = QRectF(frame.center().x() - iw * k / 2, frame.center().y() - ih * k / 2, iw * k, ih * k)
            tiny = img.scaled(max(4, iw // 40), max(4, ih // 40), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            p.drawImage(cover, tiny)          # upscaling a tiny copy smoothly = a soft blur
            p.fillRect(frame, QColor(0, 0, 0, 40))
        else:
            p.fillRect(frame, QColor(self.win.project.bar_color))
        k = min(frame.width() / iw, frame.height() / ih)
        fg = QRectF(frame.center().x() - iw * k / 2, frame.center().y() - ih * k / 2, iw * k, ih * k)
        p.drawImage(fg, img)
        p.restore()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(manager().theme.action), max(1.5, px(2))))
        p.drawRect(frame.adjusted(1, 1, -1, -1))

    def _empty(self, p, r, t):
        msg = "Drop a video here, or click Open video" if self.win.media is None else "No picture in this file"
        isz = px(44)
        draw_icon(p, "filmstrip", QRectF(r.center().x() - isz / 2, r.center().y() - isz * 1.2, isz, isz),
                  QColor(t.text_faint), 1.5)
        p.setPen(QColor(t.text_dim))
        p.setFont(manager().ui_font(1.0, 500))
        p.drawText(QRectF(r.left(), r.center().y() + px(4), r.width(), px(30)), Qt.AlignHCenter | Qt.AlignTop, msg)

    def _fill_guide(self, p, pr: QRectF, target: float, aspect: str, t):
        anchor = self.win.project.crop_anchor
        src = pr.width() / max(pr.height(), 1)
        if target < src:
            w, h = pr.height() * target, pr.height()
        else:
            w, h = pr.width(), pr.width() / target
        crop = QRectF(pr.left() + (pr.width() - w) * anchor, pr.top() + (pr.height() - h) * anchor, w, h)
        shade = QPainterPath()
        shade.addRect(pr)
        hole = QPainterPath()
        hole.addRect(crop)
        p.fillPath(shade.subtracted(hole), QColor(0, 0, 0, 165))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(t.action), max(1.5, px(2))))
        p.drawRect(crop.adjusted(1, 1, -1, -1))
        self._tag(p, crop, f"{aspect} · Fill (Crop)", t)

    def _tag(self, p, box: QRectF, tag: str, t):
        p.setFont(manager().ui_font(0.85, 600))
        fm = p.fontMetrics()
        tr = QRectF(box.left() + px(8), box.top() + px(8), fm.horizontalAdvance(tag) + px(14), fm.height() + px(6))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 170))
        p.drawRoundedRect(tr, tr.height() / 2, tr.height() / 2)
        p.setPen(QColor(t.action))
        p.drawText(tr, Qt.AlignCenter, tag)


# ------------------------------------------------------------------------------------------------ timeline
def nice_step(duration: float, target_labels: int = 10) -> float:
    for s in (0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600):
        if duration / s <= target_labels:
            return s
    return 3600


class CompactSegmented(SegmentedControl):
    """Segmented buttons with tighter padding, so all five shapes fit on one row in the export panel."""

    def _natural_widths(self):
        fm = QFontMetrics(manager().ui_font(0.96, 500))
        pad_ = round(manager().base_px * 0.62)
        return [fm.horizontalAdvance(lbl) + pad_ * 2 for _, lbl in self.items]

    def _floor(self) -> int:
        return round(manager().base_px * 2.6)


class Timeline(QWidget):
    """Custom-painted Quick Cut timeline: ruler, segments (shaded, numbered), keyframe ticks and the playhead.
    Click or drag to move the playhead; clicking a segment selects it."""
    seek = Signal(float)
    selected = Signal(str)

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setMinimumHeight(px(92))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(px(96))
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("Timeline")
        self._drag = False

    def _track(self) -> QRectF:
        m = px(10)
        top = px(28)
        return QRectF(m, top, self.width() - 2 * m, px(40))

    def x_for(self, t: float) -> float:
        tr = self._track()
        d = self.win.duration or 1.0
        return tr.left() + tr.width() * max(0.0, min(1.0, t / d))

    def t_for(self, x: float) -> float:
        tr = self._track()
        d = self.win.duration or 0.0
        return max(0.0, min(d, (x - tr.left()) / max(tr.width(), 1) * d))

    def paintEvent(self, ev):
        t = manager().theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        tr = self._track()
        d = self.win.duration
        # track bed
        p.setPen(QPen(css_color(t.field_border), 1))
        p.setBrush(css_color(t.field_bg))
        p.drawRoundedRect(tr, px(8), px(8))
        small = manager().ui_font(0.78, 500)
        p.setFont(small)
        fm = p.fontMetrics()
        if d > 0:
            step = nice_step(d)
            n = int(d / step) + 1
            for i in range(n + 1):
                tt = i * step
                if tt > d + 1e-6:
                    break
                x = self.x_for(tt)
                p.setPen(QPen(css_color(t.text_faint), 1))
                p.drawLine(QPointF(x, tr.top() - px(6)), QPointF(x, tr.top() - px(2)))
                text = fmt_time(tt, ms=step < 1)
                w = fm.horizontalAdvance(text)
                lx = min(max(x - w / 2, 0), self.width() - w)
                p.setPen(css_color(t.text_dim))
                p.drawText(QPointF(lx, tr.top() - px(9)), text)
            # segments
            proj = self.win.project
            sel = self.win.selected_id
            if proj is not None:
                for n_, seg in enumerate(proj.segments, 1):
                    x1, x2 = self.x_for(seg.start_s), self.x_for(seg.end_s)
                    r = QRectF(x1, tr.top() + px(4), max(2.0, x2 - x1), tr.height() - px(8))
                    if seg.enabled:
                        fill = QColor(t.accent)
                        fill.setAlpha(150)
                        p.setBrush(fill)
                        p.setPen(QPen(QColor(t.accent_hover), 1))
                    else:
                        p.setBrush(QColor(128, 128, 128, 40))
                        p.setPen(QPen(css_color(t.text_faint), 1, Qt.DashLine))
                    p.drawRoundedRect(r, px(5), px(5))
                    if seg.id == sel:
                        p.setBrush(Qt.NoBrush)
                        p.setPen(QPen(QColor(t.action), max(2.0, px(2))))
                        p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), px(6), px(6))
                    if r.width() > fm.horizontalAdvance("88") + px(6):
                        p.setPen(QColor(t.accent_text) if seg.enabled else css_color(t.text_faint))
                        p.setFont(manager().ui_font(0.8, 700))
                        p.drawText(r, Qt.AlignCenter, str(n_))
                        p.setFont(small)
            # keyframe ticks
            kfs = self.win.keyframes
            if kfs:
                p.setPen(QPen(QColor(t.action), 1))
                last = -10.0
                for k in kfs:
                    x = self.x_for(k)
                    if x - last < 2:
                        continue
                    last = x
                    p.drawLine(QPointF(x, tr.bottom() + px(3)), QPointF(x, tr.bottom() + px(9)))
            # playhead
            x = self.x_for(self.win.playhead)
            col = QColor(t.danger)
            p.setPen(QPen(col, max(2.0, px(2))))
            p.drawLine(QPointF(x, tr.top() - px(4)), QPointF(x, tr.bottom() + px(4)))
            tri = QPainterPath()
            s = px(6)
            tri.moveTo(x - s, tr.top() - px(4) - s)
            tri.lineTo(x + s, tr.top() - px(4) - s)
            tri.lineTo(x, tr.top() - px(4))
            tri.closeSubpath()
            p.fillPath(tri, col)
        else:
            p.setPen(css_color(t.text_faint))
            p.drawText(tr, Qt.AlignCenter, "Open a video to see its timeline")
        legend = "▮ keyframes" if self.win.keyframes else ""
        if legend:
            p.setFont(small)
            p.setPen(QColor(t.action))
            p.drawText(QRectF(tr.left(), tr.bottom() + px(10), tr.width(), px(18)), Qt.AlignRight | Qt.AlignVCenter,
                       f"{len(self.win.keyframes)} keyframes")
        p.end()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or self.win.duration <= 0:
            return
        t = self.t_for(e.position().x())
        proj = self.win.project
        if proj is not None:
            seg = proj.segment_at(t)
            if seg is not None:
                self.selected.emit(seg.id)
        self._drag = True
        self.seek.emit(t)

    def mouseMoveEvent(self, e):
        if self._drag:
            self.seek.emit(self.t_for(e.position().x()))

    def mouseReleaseEvent(self, e):
        self._drag = False


# ------------------------------------------------------------------------------------------------ segments
class SegmentRow(GlassPanel):
    def __init__(self, win, seg, n: int):
        super().__init__("card", 10)
        self.win, self.seg = win, seg
        h = QHBoxLayout(self)
        h.setContentsMargins(pad(10), pad(5), pad(6), pad(5))
        h.setSpacing(px(8))
        self.toggle = ToggleSwitch(seg.enabled)
        self.toggle.setToolTip("Include this segment in the export")
        self.toggle.setAccessibleName(f"Include segment {n}")
        self.toggle.toggled.connect(lambda on: win.toggle_segment(seg.id, on))
        h.addWidget(self.toggle)
        num = label(str(n), chip="accent" if seg.enabled else "dim")
        num.setMinimumWidth(px(26))
        h.addWidget(num)
        rng = label(f"{fmt_time(seg.start_s)}  →  {fmt_time(seg.end_s)}", "title")
        rng.setWordWrap(False)
        h.addWidget(rng, 1)
        h.addWidget(label(f"{seg.duration:.2f} s", "caption"))
        h.addWidget(tool("chevron_up", "Move up", lambda: win.move_segment(seg.id, -1)))
        h.addWidget(tool("chevron_down", "Move down", lambda: win.move_segment(seg.id, 1)))
        h.addWidget(tool("trash", "Delete segment", lambda: win.delete_segment(seg.id)))
        if seg.id == win.selected_id:
            self.set_hot(True)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, e):
        self.win.select_segment(self.seg.id, seek=True)


# ------------------------------------------------------------------------------------------------ the page
class EditorPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setAcceptDrops(False)
        root = QVBoxLayout(self)
        root.setContentsMargins(pad(18), pad(12), pad(18), pad(14))
        root.setSpacing(px(10))

        # header: file name + toolbar
        top = QHBoxLayout()
        top.setSpacing(px(10))
        col = QVBoxLayout()
        col.setSpacing(0)
        self.title = label("Quick Cut", "h2")
        self.file_label = label("", "caption")
        self.file_label.setWordWrap(False)
        col.addWidget(self.title)
        col.addWidget(self.file_label)
        top.addLayout(col, 1)
        bar, f = flow_box(px(6))
        self.b_open = bar_button("Open video", "folder", "primary", win.open_video_dialog, "Open a video (Ctrl+O)")
        self.b_proj = bar_button("Open project", "open", None, win.open_project_dialog, "Open a .tekstudio project")
        self.b_save = bar_button("Save project", "save", None, win.save_project_dialog, "Save (Ctrl+S)")
        for b in (self.b_open, self.b_proj, self.b_save):
            f.addWidget(b)
        self.b_undo = tool("undo", "Undo (Ctrl+Z)", win.undo)
        self.b_redo = tool("redo", "Redo (Ctrl+Y)", win.redo)
        f.addWidget(self.b_undo)
        f.addWidget(self.b_redo)
        top.addWidget(bar, 0, Qt.AlignVCenter)
        root.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(px(12))
        root.addLayout(body, 1)

        # left: monitor + transport + timeline + cut tools + segments
        left = QVBoxLayout()
        left.setSpacing(px(8))
        body.addLayout(left, 1)
        mon, mv = card("", "panel")
        mv.setContentsMargins(pad(10), pad(10), pad(10), pad(8))
        self.video = VideoView(win)
        mv.addWidget(self.video, 1)
        trans = QHBoxLayout()
        trans.setSpacing(px(4))
        trans.addWidget(tool("step_back", "Back one frame (Left)", lambda: win.step_frames(-1)))
        self.b_play = tool("play", "Play / pause (Space, K)", win.toggle_play)
        trans.addWidget(self.b_play)
        trans.addWidget(tool("step_fwd", "Forward one frame (Right)", lambda: win.step_frames(1)))
        self.time_label = label("0:00.000 / 0:00.000", "mono")
        self.time_label.setWordWrap(False)
        trans.addSpacing(px(6))
        trans.addWidget(self.time_label)
        self.rate_label = label("", "caption")
        trans.addWidget(self.rate_label)
        trans.addStretch(1)
        trans.addWidget(label("J  K  L", "faint"))
        trans.addSpacing(px(8))
        self.b_mute = tool("mute" if win.settings.muted else "volume", "Mute", win.toggle_mute)
        trans.addWidget(self.b_mute)
        self.volume = QSlider(Qt.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(win.settings.volume)
        self.volume.setFixedWidth(px(110))
        self.volume.setAccessibleName("Volume")
        self.volume.valueChanged.connect(win.set_volume)
        trans.addWidget(self.volume)
        mv.addLayout(trans)
        left.addWidget(mon, 1)

        tl, tv = card("")
        tv.setContentsMargins(pad(10), pad(6), pad(10), pad(8))
        self.timeline = Timeline(win)
        self.timeline.seek.connect(win.seek)
        self.timeline.selected.connect(lambda gid: win.select_segment(gid, seek=False))
        tv.addWidget(self.timeline)
        cut, cf = flow_box(px(6))
        cf.addWidget(bar_button("Mark In", "mark_in", None, win.mark_in, "Start the selected segment here (I)"))
        cf.addWidget(bar_button("Mark Out", "mark_out", None, win.mark_out, "End the selected segment here (O)"))
        cf.addWidget(bar_button("Split at playhead", "split", None, win.split_here, "Split here (S)"))
        self.snap = LabeledToggle("Snap to keyframe", win.project.snap_to_keyframes if win.project else
                                  win.settings.snap_to_keyframes, "Cuts land on the nearest keyframe, so a lossless "
                                  "copy starts exactly where you marked")
        self.snap.toggled.connect(win.set_snap)
        cf.addWidget(self.snap)
        tv.addWidget(cut)
        left.addWidget(tl)

        sg, sv = card("")
        sv.setContentsMargins(pad(12), pad(8), pad(10), pad(8))
        self.seg_head = label("SEGMENTS", "eyebrow")
        sv.addWidget(self.seg_head)
        self.seg_box = QVBoxLayout()
        self.seg_box.setSpacing(px(4))
        holder = QWidget()
        holder.setLayout(self.seg_box)
        sc = QScrollArea()
        sc.setWidget(holder)
        sc.setWidgetResizable(True)
        sc.setFrameShape(QScrollArea.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        sc.setMinimumHeight(px(96))
        sc.setMaximumHeight(px(150))
        sv.addWidget(sc)
        left.addWidget(sg)

        # right: export & reframe
        ex, ev = card("", "panel")
        ex.setFixedWidth(max(px(356), 320))
        ev.setContentsMargins(pad(16), pad(14), pad(16), pad(14))
        ev.setSpacing(px(7))
        ev.addWidget(label("EXPORT & REFRAME", "eyebrow"))
        self.badge_row = QHBoxLayout()
        self.badge_row.setContentsMargins(0, 0, 0, 0)
        ev.addLayout(self.badge_row)
        self.reasons = label("", "caption", wrap=True)
        ev.addWidget(self.reasons)
        ev.addSpacing(px(2))
        ev.addWidget(label("Preset", "title"))
        cur = PRESET_KEYS.index(win.project.preset) if win.project and win.project.preset in PRESET_KEYS else 0
        self.preset = fit_combo([PRESETS[k].label for k in PRESET_KEYS], cur, "Export preset")
        self.preset.currentIndexChanged.connect(lambda i: win.set_preset(PRESET_KEYS[i]))
        ev.addWidget(self.preset)
        self.preset_desc = label("", "caption", wrap=True)
        ev.addWidget(self.preset_desc)
        ev.addWidget(label("Shape", "title"))
        self.aspect = CompactSegmented(ASPECT_ITEMS, win.project.aspect if win.project else "source")
        self.aspect.setAccessibleName("Aspect ratio")
        self.aspect.changed.connect(win.set_aspect)
        ev.addWidget(self.aspect)
        ev.addWidget(label("Fit", "title"))
        fits = [k for k, _ in FIT_ITEMS]
        self.fit = fit_combo([lbl for _, lbl in FIT_ITEMS], fits.index(win.project.fit) if win.project else 0, "Fit mode")
        self.fit.currentIndexChanged.connect(lambda i: win.set_fit(fits[i]))
        ev.addWidget(self.fit)
        arow = QHBoxLayout()
        arow.addWidget(label("Crop position", "title"))
        arow.addStretch(1)
        self.anchor_val = label("", "caption")
        arow.addWidget(self.anchor_val)
        ev.addLayout(arow)
        self.anchor = QSlider(Qt.Horizontal)
        self.anchor.setRange(0, 100)
        self.anchor.setValue(round((win.project.crop_anchor if win.project else 0.4) * 100))
        self.anchor.setAccessibleName("Crop position")
        self.anchor.sliderReleased.connect(lambda: win.set_anchor(self.anchor.value() / 100))
        self.anchor.valueChanged.connect(lambda v: (self.anchor_val.setText(f"{v}%"),
                                                    None if self.anchor.isSliderDown() else win.set_anchor(v / 100)))
        ev.addWidget(self.anchor)
        ev.addWidget(label("0% = left / top · 40% suits talking heads", "faint"))
        ev.addSpacing(px(4))
        self.encoder = label("", "caption", wrap=True)
        ev.addWidget(self.encoder)
        ev.addStretch(1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(px(8))
        ev.addWidget(self.progress)
        self.status = label("", "caption", wrap=True)
        ev.addWidget(self.status)
        brow, bf = flow_box(px(6))
        self.b_export = bar_button("Export", "export", "primary", win.export_dialog, "Export (Ctrl+E)")
        self.b_cancel = bar_button("Cancel", "close", "danger", win.cancel_export)
        self.b_log = bar_button("View export log", "log", "flat", win.open_log)
        for b in (self.b_export, self.b_cancel, self.b_log):
            bf.addWidget(b)
        ev.addWidget(brow)
        body.addWidget(ex, 0)
        self.refresh()

    # ---- refresh from window state ------------------------------------------------------------
    def refresh(self):
        w = self.win
        proj, info = w.project, w.media
        self.file_label.setText(w.file_caption())
        self.b_undo.setEnabled(w.undo_stack.can_undo)
        self.b_redo.setEnabled(w.undo_stack.can_redo)
        self.b_save.setEnabled(proj is not None)
        self.refresh_time()
        # segments
        while self.seg_box.count():
            it = self.seg_box.takeAt(0)
            wdg = it.widget()
            if wdg is not None:
                wdg.setParent(None)
                wdg.deleteLater()
        if proj is not None and proj.segments:
            for n, seg in enumerate(proj.segments, 1):
                self.seg_box.addWidget(SegmentRow(w, seg, n))
            on = proj.enabled_segments
            self.seg_head.setText(f"SEGMENTS · {len(on)} of {len(proj.segments)} in the export · "
                                  f"{fmt_time(proj.total_duration)} total")
        else:
            self.seg_box.addWidget(label("No segments yet. Open a video: it starts as one segment you can trim "
                                         "and split.", "caption", wrap=True))
            self.seg_head.setText("SEGMENTS")
        self.seg_box.addStretch(1)
        # export panel
        while self.badge_row.count():
            it = self.badge_row.takeAt(0)
            wdg = it.widget()
            if wdg is not None:
                wdg.setParent(None)
                wdg.deleteLater()
        ok, reasons = w.lossless_state()
        if proj is None:
            pill = Pill("Open a video to start", ("#6B6B6B", "#FFFFFF"))
        elif ok:
            pill = Pill("Lossless Stream Copy", LOSSLESS_GREEN)
        else:
            pill = Pill("Re-encode", REENCODE_AMBER)
        self.badge_row.addWidget(pill)
        self.badge_row.addStretch(1)
        if proj is not None and ok and not reasons:
            reasons = ["Original quality, no re-encoding. Export takes seconds."]
        self.reasons.setText("\n".join(reasons))
        preset = PRESETS.get(proj.preset) if proj else PRESETS["lossless-copy"]
        self.preset_desc.setText(preset.description if preset else "")
        forced = preset.forced_aspect if preset else None
        self.aspect.setEnabled(proj is not None and not forced and preset.kind != "audio")
        if forced and self.aspect.current != forced:
            self.aspect.current = forced
            self.aspect.update()
        reframing = proj is not None and preset.kind != "audio" and (forced or proj.aspect) != "source"
        self.fit.setEnabled(reframing)
        self.anchor.setEnabled(reframing and proj.fit == "fill")
        self.anchor_val.setText(f"{self.anchor.value()}%")
        self.encoder.setText(w.encoder_text(ok))
        running = w.exporting
        self.b_export.setEnabled(proj is not None and not running and bool(proj.enabled_segments))
        self.b_cancel.setVisible(running)
        self.progress.setVisible(running or w.export_fraction > 0)
        self.progress.setValue(round(w.export_fraction * 1000))
        self.status.setText(w.export_status)
        self.video.update()
        self.timeline.update()

    def refresh_time(self):
        w = self.win
        self.time_label.setText(f"{fmt_time(w.playhead)} / {fmt_time(w.duration)}")
        self.rate_label.setText(f"{w.rate:g}×" if w.playing and abs(w.rate - 1) > 1e-3 else "")
        self.b_play.set_icon_name("pause" if w.playing else "play")
        self.timeline.update()
