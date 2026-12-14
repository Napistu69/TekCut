"""GlassShell: the reusable glass main window for TekTribe tools.

Slim title bar (or the normal Windows frame), sidebar with nav and optional groups, stacked pages, the settings
overlay with the built-in Appearance page, a toast slot, edge resizing, 4K-aware backdrop, optional Mica.

An app subclasses GlassShell and overrides nav_items(), settings_sections() and, if it likes, sidebar_groups(),
sidebar_footer() and preview_text(). Pages are built by factories, because a look change (theme, font size,
UI scale) rebuilds every widget; keep app state outside the widgets and redraw from it."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from PySide6.QtCore import QEvent, QObject, QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QKeySequence, QPainter, QPainterPath, QPen, QShortcut
from PySide6.QtWidgets import QApplication, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from . import mica
from .background import make_backdrop, mica_backdrop
from .flowlayout import FlowLayout
from .icons import draw_icon
from .manager import css_color, manager
from .settings_kit import APPEARANCE, PreviewText, Section, SettingsPanel
from .widgets import GlassPanel, NavButton, TitleBar, button, label, mgr

EDGE = 7          # px of invisible resize border around the frameless window
RADIUS = 12       # outer corner radius while not maximised
SETTINGS = "settings"


@dataclass
class NavItem:
    """A sidebar entry. build() makes its page; key "settings" with build=None opens the settings overlay."""
    key: str
    icon: str
    text: str
    build: Callable[[], QWidget] | None = None
    bottom: bool = False          # pinned to the bottom of the sidebar


@dataclass
class SidebarAction:
    text: str
    icon: str
    callback: Callable[[], None]
    tip: str = ""


@dataclass
class SidebarGroup:
    """A collapsible group of quick actions under the nav (e.g. presets)."""
    title: str
    actions: list[SidebarAction] = field(default_factory=list)


@dataclass
class ToastSpec:
    title: str
    body: str
    actions: list[tuple[str, str | None, Callable[[], None] | None]]   # (text, button variant, callback)


@dataclass
class MessageSpec:
    title: str
    body: str
    buttons: list[tuple[str, str | None, Callable[[], None] | None]]
    rich: bool = False                         # body is simple HTML (links open in the browser)
    on_dismiss: Callable[[], None] | None = None


class MessageOverlay(QWidget):
    """A glass message box drawn inside the window (dims the window behind it). Replaces QMessageBox, which
    cannot be themed as glass. Esc or a click outside = dismiss."""

    def __init__(self, spec: MessageSpec, on_close, parent=None):
        super().__init__(parent)
        self.spec = spec
        self._on_close = on_close
        k = mgr().base_px / 14
        outer = QVBoxLayout(self)
        outer.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.panel = GlassPanel("panel", 18)
        self._fit_panel()
        row.addWidget(self.panel, 10)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)
        v = QVBoxLayout(self.panel)
        v.setContentsMargins(round(28 * k), round(24 * k), round(28 * k), round(22 * k))
        v.setSpacing(round(10 * k))
        self.title = label(spec.title, "h2")
        v.addWidget(self.title)
        self.body = label(spec.body, "dim", wrap=True)
        if spec.rich:
            self.body.setTextFormat(Qt.RichText)
            self.body.setOpenExternalLinks(True)
            self.body.setTextInteractionFlags(Qt.TextBrowserInteraction)
        v.addWidget(self.body)
        v.addSpacing(round(6 * k))
        brow = FlowLayout(spacing=round(10 * min(k, 2.5)))   # buttons wrap at big text instead of overflowing
        self.buttons = []
        for text, variant, cb in spec.buttons or [("OK", "primary", None)]:
            b = button(text, variant)
            b.keep_full_text = True
            b.clicked.connect(lambda _=False, c=cb: self._finish(c))
            brow.addWidget(b)
            self.buttons.append(b)
        v.addLayout(brow)
        self.setFocusPolicy(Qt.StrongFocus)

    def _fit_panel(self):
        """TekSQL: never wider than the window. At 28 pt / 200% the old fixed 420-620 px (times the text factor)
        was wider than a 2100 px window, so the message and its buttons ran off the side."""
        k = mgr().base_px / 14
        host = self.width() or (self.parentWidget().width() if self.parentWidget() is not None else 0)
        room = max(200, host - 2 * round(24 * min(k, 2.5))) if host else round(620 * k)
        self.panel.setMaximumWidth(min(round(620 * k), room))
        self.panel.setMinimumWidth(min(round(420 * k), room))

    def resizeEvent(self, e):
        self._fit_panel()
        super().resizeEvent(e)

    def _finish(self, cb):
        self._on_close()
        if cb:
            cb()

    def dismiss(self):
        self._finish(self.spec.on_dismiss)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.dismiss()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if not self.panel.geometry().contains(e.position().toPoint()):
            self.dismiss()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), css_color(mgr().theme.scrim))
        p.end()


class GroupHeader(QWidget):
    """Collapsible group title in the sidebar."""

    def __init__(self, text: str, expanded: bool = True, parent=None):
        super().__init__(parent)
        self.text, self.expanded = text, expanded
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(round(28 * mgr().base_px / 14))
        self.on_toggle = None

    def mousePressEvent(self, e):
        self.expanded = not self.expanded
        self.update()
        if self.on_toggle:
            self.on_toggle(self.expanded)

    def paintEvent(self, ev):
        t = mgr().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        p.setFont(mgr().ui_font(0.8, 700))
        p.setPen(css_color(t.text_faint, 1.2))
        s = mgr().base_px * 0.95
        draw_icon(p, "chevron_down" if self.expanded else "chevron_right", QRectF(14, (self.height() - s) / 2, s, s),
                  css_color(t.text_faint, 1.2), 2.0)
        p.drawText(QRectF(14 + s + 6, 0, self.width(), self.height()), Qt.AlignVCenter, self.text.upper())
        p.end()


class Sidebar(GlassPanel):
    def __init__(self, shell: "GlassShell"):
        super().__init__("sidebar", 0)
        k = mgr().base_px / 14
        self.setFixedWidth(round(204 * k))
        # the entries live in a scroll area: when text is huge and the window is short they scroll instead of
        # being squashed on top of each other
        from .layout import scrolled
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        self.scroll = scrolled(inner)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll)
        v = QVBoxLayout(inner)
        v.setContentsMargins(round(10 * k), round(10 * k), round(10 * k), round(12 * k))
        v.setSpacing(round(2 * k))
        self.buttons: dict[str, NavButton] = {}
        self.group_buttons: dict[str, list[NavButton]] = {}
        items = shell.nav_items()

        def add(item: NavItem):
            b = NavButton(item.icon, item.text, shell.badge(item.key))
            b.setChecked(False)
            b.clicked.connect(lambda _=False, kk=item.key: shell.navigate(kk))
            self.buttons[item.key] = b
            v.addWidget(b)

        for item in items:
            if not item.bottom:
                add(item)
        for g in shell.sidebar_groups():
            v.addSpacing(round(14 * k))
            expanded = shell._group_open.get(g.title, True)
            gh = GroupHeader(g.title, expanded)
            v.addWidget(gh)
            box = QWidget()
            gv = QVBoxLayout(box)
            gv.setContentsMargins(0, 0, 0, 0)
            gv.setSpacing(0)
            btns = []
            for a in g.actions:
                b = NavButton(a.icon, a.text, compact=True)
                b.setCheckable(False)
                if a.tip:
                    b.setToolTip(a.tip)
                b.clicked.connect(lambda _=False, cb=a.callback: cb())
                gv.addWidget(b)
                btns.append(b)
            self.group_buttons[g.title] = btns
            box.setVisible(expanded)
            v.addWidget(box)

            def toggled(on, title=g.title, w=box):
                shell._group_open[title] = on
                w.setVisible(on)
            gh.on_toggle = toggled
        v.addStretch(1)
        for item in items:
            if item.bottom:
                add(item)
        foot = shell.sidebar_footer()
        if foot is not None:
            v.addSpacing(round(8 * k))
            v.addWidget(foot)

    def check(self, key: str):
        for k, b in self.buttons.items():
            b.setChecked(k == key)


class Toast(GlassPanel):
    """Small card in the bottom-right corner with up to a few buttons. Any button closes it."""

    def __init__(self, spec: ToastSpec, on_close, parent=None):
        super().__init__("panel", 14, parent)
        self.spec = spec
        k = mgr().base_px / 14
        v = QVBoxLayout(self)
        v.setContentsMargins(round(18 * k), round(15 * k), round(18 * k), round(15 * k))
        v.setSpacing(round(6 * k))
        head = QHBoxLayout()
        head.setSpacing(8)
        dot = label("")
        dot.setFixedSize(round(8 * k), round(8 * k))
        dot.setStyleSheet(f"background:{mgr().theme.accent}; border-radius:{round(4 * k)}px; padding:0; border:none;")
        head.addWidget(dot, 0, Qt.AlignVCenter)
        self.title = label(spec.title, "title")
        head.addWidget(self.title)
        head.addStretch(1)
        v.addLayout(head)
        self.body = label(spec.body, "dim", wrap=True)
        v.addWidget(self.body)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        self.buttons = []
        for text, variant, cb in spec.actions or [("OK", "primary", None)]:
            b = button(text, variant)
            b.clicked.connect(lambda _=False, c=cb: (on_close(), c() if c else None))
            row.addWidget(b)
            self.buttons.append(b)
        v.addSpacing(4)
        v.addLayout(row)
        self.setFixedWidth(round(340 * k))


class GlassShell(QWidget):
    """Base window. Subclass and override the four hooks below."""

    def __init__(self, app_name: str, version: str, glyph: str = "grid", start_page: str | None = None,
                 defer_build: bool = False, logo_path=None, split_prefix: str = ""):
        """defer_build=True: the subclass sets up its own state first, then calls self.build()."""
        super().__init__()
        self.app_name, self.version, self.glyph = app_name, version, glyph
        self.logo_path, self.split_prefix = logo_path, split_prefix
        if logo_path:
            from PySide6.QtGui import QIcon
            self.setWindowIcon(QIcon(str(logo_path)))
        manager().apply()
        self.backdrop = None
        self.toast: Toast | None = None
        self._toast_spec: ToastSpec | None = None
        self.message: MessageOverlay | None = None
        self._message_spec: MessageSpec | None = None
        self._edge_cursor = False
        self._settings_open = False
        self._mica_on = False
        self._group_open: dict[str, bool] = {}
        self._page_key = start_page or ""
        self.pages: dict[str, QWidget] = {}
        self.setWindowTitle(app_name)
        self.setMinimumSize(900, 600)
        self.resize(1280, 800)
        self._apply_frame()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self.refresh_backdrop)
        self._built = False
        if not defer_build:
            self.build()
        QShortcut(QKeySequence("Ctrl+,"), self, activated=lambda: self.open_settings())
        QApplication.instance().installEventFilter(self)

    # ---- hooks for the app -----------------------------------------------------
    def nav_items(self) -> list[NavItem]:
        return [NavItem(SETTINGS, "settings", "Settings", None, bottom=True)]

    def settings_sections(self) -> list[Section]:
        return [Section(APPEARANCE, "Appearance", "palette")]

    def sidebar_groups(self) -> list[SidebarGroup]:
        return []

    def sidebar_footer(self) -> QWidget | None:
        return label(f"v{self.version}", "faint")

    def preview_text(self) -> PreviewText:
        return PreviewText()

    def badge(self, key: str) -> str:
        """Small count shown next to a nav entry (e.g. queue length). Empty = none."""
        return ""

    def on_built(self) -> None:
        """Called after the widgets are (re)built; refresh pages from app state here."""

    # ---- frame --------------------------------------------------------------
    def _apply_frame(self):
        ap = manager().appearance
        native = ap.native_frame
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.FramelessWindowHint, not native)
        self.setAttribute(Qt.WA_TranslucentBackground, (not native) or (ap.mica and mica.supported()))
        if was_visible:
            self.show()
        self._sync_mica()

    def _sync_mica(self):
        want = manager().appearance.mica and mica.supported()
        if want and self.isVisible():
            self._mica_on = mica.apply(int(self.winId()), True)
        elif self._mica_on:
            mica.apply(int(self.winId()), False)
            self._mica_on = False

    @property
    def mica_active(self) -> bool:
        return self._mica_on

    def _radius(self) -> int:
        if manager().appearance.native_frame or self.isMaximized() or self.isFullScreen():
            return 0
        return RADIUS

    # ---- build / rebuild ----------------------------------------------------
    def build(self):
        if not self._built:
            self._built = True
            self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.titlebar = TitleBar(self.app_name, self.glyph, logo_path=self.logo_path, split_prefix=self.split_prefix)
        self.titlebar.setVisible(not manager().appearance.native_frame)
        root.addWidget(self.titlebar)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.sidebar = Sidebar(self)
        body.addWidget(self.sidebar)
        self.stack = QStackedWidget()
        self.pages = {}
        for item in self.nav_items():
            if item.build is not None:
                page = item.build()
                self.pages[item.key] = page
                self.stack.addWidget(page)
        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)

        self.settings_panel = SettingsPanel(self.settings_sections(), self.set_appearance,
                                            f"{self.app_name} {self.version}", self.preview_text(), self)
        self.settings_panel.closed.connect(self._settings_closed)
        self.settings_panel.hide()
        if self._page_key not in self.pages:
            self._page_key = next(iter(self.pages), "")
        if self._page_key:
            self.navigate(self._page_key)
        self.toast = None
        if self._toast_spec is not None:
            self._make_toast(self._toast_spec)
        self.message = None
        if self._message_spec is not None:
            self._make_message(self._message_spec)
        self.on_built()

    def _teardown(self):
        for ch in self.children():
            if isinstance(ch, QWidget):
                ch.setParent(None)
                ch.deleteLater()
        lay = self.layout()
        if lay is not None:
            QWidget().setLayout(lay)

    def set_appearance(self, **changes):
        """Called by the Appearance page. Saves the choice, restyles, and rebuilds the screens."""
        m = manager()
        ap = m.appearance
        frame_changed = any(key in changes and changes[key] != getattr(ap, key) for key in ("native_frame", "mica"))
        for key, v in changes.items():
            setattr(ap, key, v)
        m.save()
        QTimer.singleShot(0, lambda: self._restyle(frame_changed))

    def rebuild(self):
        """Redraw everything (keeps the open settings section and scroll position)."""
        self._restyle(False)

    def _restyle(self, frame_changed: bool):
        reopen = self._settings_open
        section = getattr(self.settings_panel, "current", APPEARANCE)
        pages = self.settings_panel.pages
        scroll = pages[section].verticalScrollBar().value() if section in pages else 0
        manager().apply()
        self._teardown()
        if frame_changed:
            self._apply_frame()
        self._build()
        self.backdrop = None
        self.ensure_backdrop()
        if reopen:
            self.open_settings(section)
            QTimer.singleShot(0, lambda: self.settings_panel.pages[section].verticalScrollBar().setValue(scroll))
        self.update()

    # ---- navigation -----------------------------------------------------------
    def navigate(self, key: str):
        if key == SETTINGS and key not in self.pages:
            self.open_settings()
            return
        if key not in self.pages:
            return
        if self._settings_open:
            self.settings_panel.close_panel()
        self._page_key = key
        self.stack.setCurrentWidget(self.pages[key])
        self.sidebar.check(key)

    @property
    def current_page(self) -> str:
        return self._page_key

    def open_settings(self, section: str | None = None):
        self._settings_open = True
        top = self.titlebar.height() if self.titlebar.isVisible() else 0
        self.settings_panel.setGeometry(0, top, self.width(), self.height() - top)
        if section is None:
            section = self.settings_panel.sections[0].key
        self.settings_panel.show_section(section)
        self.settings_panel.show()
        self.settings_panel.raise_()
        if self.toast is not None:
            self.toast.raise_()
        if SETTINGS in self.sidebar.buttons:
            self.sidebar.buttons[SETTINGS].setChecked(True)
        self.settings_panel.setFocus()

    def _settings_closed(self):
        self._settings_open = False
        self.sidebar.check(self._page_key)

    def set_badge(self, key: str, text: str):
        b = self.sidebar.buttons.get(key)
        if b is not None and getattr(b, "badge", None) != text:
            b.badge = text
            b.update()

    # ---- toast ---------------------------------------------------------------------
    def show_toast(self, title: str, body: str, actions=None):
        """actions: list of (text, variant, callback). Shown until a button is pressed."""
        self.hide_toast()
        self._toast_spec = ToastSpec(title, body, list(actions or []))
        self._make_toast(self._toast_spec)

    def _make_toast(self, spec: ToastSpec):
        self.toast = Toast(spec, self.hide_toast, self)
        self.toast.show()
        QTimer.singleShot(0, self._place_toast)

    def hide_toast(self):
        self._toast_spec = None
        if self.toast is not None:
            self.toast.hide()
            self.toast.deleteLater()
            self.toast = None

    def _place_toast(self):
        if self.toast is None:
            return
        k = mgr().base_px / 14
        self.toast.adjustSize()
        self.toast.move(self.width() - self.toast.width() - round(28 * k),
                        self.height() - self.toast.height() - round(28 * k))
        self.toast.raise_()

    # ---- in-window message box -------------------------------------------------------
    def show_message(self, title: str, body: str, buttons=None, rich: bool = False, on_dismiss=None) -> MessageOverlay:
        """buttons: list of (text, variant, callback). Non-blocking: callbacks run when a button is pressed."""
        self.hide_message()
        self._message_spec = MessageSpec(title, body, list(buttons or []), rich, on_dismiss)
        return self._make_message(self._message_spec)

    def _make_message(self, spec: MessageSpec) -> MessageOverlay:
        self.message = MessageOverlay(spec, self.hide_message, self)
        self.message.setGeometry(self._overlay_rect())
        self.message.show()
        self.message.raise_()
        self.message.setFocus()
        return self.message

    def _overlay_rect(self):
        top = self.titlebar.height() if self.titlebar.isVisible() else 0
        return self.rect().adjusted(0, top, 0, 0)

    def hide_message(self):
        self._message_spec = None
        if self.message is not None:
            self.message.hide()
            self.message.deleteLater()
            self.message = None

    # ---- backdrop -----------------------------------------------------------------
    def ensure_backdrop(self):
        if self.backdrop is None or self._timer.isActive():
            self._timer.stop()
            self.refresh_backdrop()

    def refresh_backdrop(self):
        ap, th = manager().appearance, manager().theme
        dpr = self.devicePixelRatioF()
        if self._mica_on:
            self.backdrop = mica_backdrop(th, self.width(), self.height(), dpr)
        else:
            self.backdrop = make_backdrop(th, self.width(), self.height(), dpr, ap.background, ap.dim)
        self.update()

    def paintEvent(self, ev):
        if self.backdrop is None:
            self.refresh_backdrop()
        t = manager().theme
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = self._radius()
        rect = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        p.setClipPath(path)
        if self._mica_on:
            p.setCompositionMode(QPainter.CompositionMode_Source)
        p.drawPixmap(self.rect(), self.backdrop.sharp)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setClipping(False)
        if not manager().appearance.native_frame:
            p.setPen(QPen(css_color(t.border_hot, 0.7), 1))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        p.end()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.backdrop is not None:
            self._timer.start()
        if self._settings_open:
            top = self.titlebar.height() if self.titlebar.isVisible() else 0
            self.settings_panel.setGeometry(0, top, self.width(), self.height() - top)
        if self.message is not None:
            self.message.setGeometry(self._overlay_rect())
        self._place_toast()

    def showEvent(self, e):
        super().showEvent(e)
        if not manager().appearance.native_frame:
            mica.frameless_fix(int(self.winId()))
        if manager().appearance.mica and not self._mica_on:
            self._sync_mica()
            if self._mica_on:
                self.backdrop = None
        QTimer.singleShot(0, self._place_toast)

    def changeEvent(self, e):
        if e.type() == QEvent.WindowStateChange:
            self.titlebar.sync_state()
            self.update()
        super().changeEvent(e)

    # ---- edge resizing for the frameless window ------------------------------------
    def eventFilter(self, obj: QObject, ev) -> bool:
        if manager().appearance.native_frame or self.isMaximized() or self.isFullScreen() or not self.isVisible():
            return False
        et = ev.type()
        if et not in (QEvent.MouseMove, QEvent.MouseButtonPress) or not isinstance(obj, QWidget) or obj.window() is not self:
            return False
        gp = ev.globalPosition().toPoint()
        lp = self.mapFromGlobal(gp)
        edges = self._edges_at(lp)
        if et == QEvent.MouseMove:
            if edges:
                shape = self._cursor_for(edges)
                if not self._edge_cursor:
                    QGuiApplication.setOverrideCursor(shape)
                    self._edge_cursor = True
                else:
                    QGuiApplication.changeOverrideCursor(shape)
            elif self._edge_cursor:
                QGuiApplication.restoreOverrideCursor()
                self._edge_cursor = False
        elif et == QEvent.MouseButtonPress and edges and ev.button() == Qt.LeftButton:
            h = self.windowHandle()
            if h is not None:
                h.startSystemResize(edges)
                return True
        return False

    def _edges_at(self, p: QPoint) -> Qt.Edges:
        e = Qt.Edges()
        if p.x() <= EDGE:
            e |= Qt.LeftEdge
        if p.x() >= self.width() - EDGE:
            e |= Qt.RightEdge
        if p.y() <= EDGE:
            e |= Qt.TopEdge
        if p.y() >= self.height() - EDGE:
            e |= Qt.BottomEdge
        return e

    @staticmethod
    def _cursor_for(edges: Qt.Edges) -> Qt.CursorShape:
        L, R, T, B = Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge
        if (edges & L and edges & T) or (edges & R and edges & B):
            return Qt.SizeFDiagCursor
        if (edges & R and edges & T) or (edges & L and edges & B):
            return Qt.SizeBDiagCursor
        if edges & (L | R):
            return Qt.SizeHorCursor
        return Qt.SizeVerCursor

    def closeEvent(self, e):
        QApplication.instance().removeEventFilter(self)
        if self._edge_cursor:
            QGuiApplication.restoreOverrideCursor()
            self._edge_cursor = False
        super().closeEvent(e)
