"""About: what TekStudio is, what it is built on (with licences), this PC's details, and the GitHub / overseer.ae
links. The update check here only runs when clicked."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from .. import APP_VERSION
from .editor import bar_button
from .parts import breakable
from .theme.brand import AppLogo, SplitTitle
from .theme.flowlayout import FlowLayout
from .theme.layout import SideBySide, pad, px, scroll_page
from .theme.widgets import AppMark, GlassPanel, label


def title_widget(win, role: str | None = None) -> SplitTitle:
    a, b = win.title_roles()
    t = SplitTitle("Tek", "Studio", first_role=a, second_role=b)
    if role:
        t.setProperty("role", role)
    return t


class AboutPage(QWidget):
    BUILT_ON = [("FFmpeg (LGPL build)", "LGPL-3.0+", "Cuts, joins and exports, as a separate program"),
                ("Qt for Python (PySide6)", "LGPL-3.0", "The window, the controls and the preview player"),
                ("Python", "PSF", "The language TekStudio is written in")]

    def __init__(self, win):
        super().__init__()
        self.win = win
        root = scroll_page(self, 8)
        wrap = QHBoxLayout()
        wrap.addStretch(1)
        panel = GlassPanel("panel", 20)
        panel.setMaximumWidth(px(780))
        panel.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        wrap.addWidget(panel, 100)
        wrap.addStretch(1)
        root.addLayout(wrap)
        root.addStretch(1)
        v = QVBoxLayout(panel)
        side = min(pad(24), 28)
        v.setContentsMargins(side, pad(28), side, pad(26))
        v.setSpacing(px(8))
        logo = AppLogo(win.logo_path, 68)
        col_holder = QWidget()
        col = QVBoxLayout(col_holder)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(3)
        row = FlowLayout(spacing=10)
        self.title = title_widget(win, "h1")
        row.addWidget(self.title)
        row.addWidget(label(f"v{APP_VERSION}", chip="accent"))
        col.addLayout(row)
        col.addWidget(label("A small, fast video editor for the Tribe. Quick Cut: trim, split and merge with a "
                            "lossless stream copy, or reframe for vertical, square and social posts. No account, no "
                            "cloud, no tracking, no watermark, nothing behind a paywall. Your originals are only read, "
                            "never changed. MIT licence.", "dim", wrap=True))
        v.addWidget(SideBySide(logo if logo.has_image() else AppMark(68, "cut"), col_holder, min_main=300,
                               spacing=20))
        v.addSpacing(px(10))
        v.addWidget(label("THIS COMPUTER", "eyebrow", wrap=True))
        self.info = {}
        for key, name in (("ffmpeg", "ffmpeg"), ("settings", "Settings folder"), ("display", "Display")):
            v.addWidget(label(name, "title"))
            lb = label("", "caption", wrap=True)
            lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.info[key] = lb
            v.addWidget(lb)
        v.addSpacing(px(10))
        v.addWidget(label("BUILT ON", "eyebrow", wrap=True))
        for name, lic, why in self.BUILT_ON:
            r = FlowLayout(spacing=px(14))
            r.setContentsMargins(0, px(7), 0, px(7))
            r.addWidget(label(name, "title", wrap=True))
            r.addWidget(label(why, "caption", wrap=True))
            r.addWidget(label(lic, chip="accent"))
            holder = QWidget()
            holder.setLayout(r)
            v.addWidget(holder)
        v.addSpacing(px(6))
        v.addWidget(label("TekStudio only goes online when you click “Check for updates” (one question to GitHub; "
                          "nothing about you or your files is sent). ffmpeg is only allowed to open files on this PC.",
                          "faint", wrap=True))
        v.addSpacing(px(12))
        row = FlowLayout(spacing=10)
        row.setContentsMargins(0, 0, 0, 0)
        self.gh = bar_button("GitHub", "link", "primary", lambda: win.open_url(win.URL_GITHUB))
        self.ov = bar_button("overseer.ae", "link", None, lambda: win.open_url(win.URL_OVERSEER))
        self.up = bar_button("Check for updates", "retry", None, lambda: win.check_updates(manual=True))
        self.copy = bar_button("Copy details", "paste", None, win.copy_details)
        for b in (self.gh, self.ov, self.up, self.copy):
            row.addWidget(b)
        holder = QWidget()
        holder.setLayout(row)
        v.addWidget(holder)
        self.update_status = label(win.update_status, "caption", wrap=True)
        v.addWidget(self.update_status)
        self.refresh()

    def refresh(self):
        for key, text in self.win.about_info().items():
            if key in self.info:
                self.info[key].setText(breakable(text))
        self.update_status.setText(self.win.update_status)
