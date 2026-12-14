"""TekCut's main window: the glass shell wired to the player, the project, the engine and the export runner.

All app state lives here, never only in widgets, because a look change rebuilds every widget."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import webbrowser

from PySide6.QtCore import QObject, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import QFileDialog

from .. import APP_NAME, APP_VERSION, URL_GITHUB, URL_OVERSEER, updates
from ..core import compiler
from ..core import ffmpeg_runner as fr
from ..core.media import MediaInfo, ProbeError, fmt_time, nearest_keyframe, probe_keyframes, probe_media
from ..core.paths import config_dir, export_log_path
from ..core.presets import PRESETS
from ..core.project import EXTENSION, LEGACY_EXTENSION, Project, ProjectError, UndoStack
from ..settings import Settings
from . import settings_pages
from .about import AboutPage
from .editor import EditorPage
from .tasks import run_task
from .theme.manager import manager
from .theme.settings_kit import PreviewText
from .theme.shell import SETTINGS, GlassShell, NavItem
from .theme.widgets import label

VIDEO_FILTER = ("Video and audio (*.mp4 *.mov *.m4v *.mkv *.webm *.avi *.mts *.m2ts *.ts *.mpg *.mpeg *.wmv *.flv "
                "*.3gp *.mp3 *.m4a *.wav *.flac *.ogg *.opus);;All files (*)")
PROJECT_FILTER = f"TekCut project (*{EXTENSION} *{LEGACY_EXTENSION})"
TITLE_ROLES = {"jungle": ("action", "text")}      # theme key -> ("Tek" role, "Cut" role)
DEFAULT_TITLE_ROLES = ("action", "danger")        # Ember: gold #D9A441 "Tek" + ember #E5573B "Cut"


def asset_path(*parts: str) -> str:
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))
    return os.path.join(base, "assets", *parts)


def default_open_path(path: str) -> None:
    if not path:
        return
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))


class Bridge(QObject):
    progress = Signal(object)
    finished = Signal(object, object)       # (output path | None, error | None)
    caps_ready = Signal(object)
    update_done = Signal(object, bool)


class CutWindow(GlassShell):
    URL_GITHUB = URL_GITHUB
    URL_OVERSEER = URL_OVERSEER

    def __init__(self, settings: Settings | None = None, interactive: bool = True, startup_checks: bool = True,
                 with_player: bool = True):
        icon = asset_path("icon.png")
        super().__init__(APP_NAME, APP_VERSION, glyph="cut", start_page="edit", defer_build=True,
                         logo_path=icon if os.path.isfile(icon) else None, split_prefix="Tek")
        self.settings = settings or Settings.load()
        self.interactive = interactive
        self.open_path = default_open_path
        self.open_url = webbrowser.open
        self.tools = fr.locate()
        self.caps: fr.Capabilities | None = None
        self.caps_status = "Checking what this PC's ffmpeg and graphics card can do…" if self.tools else \
            "ffmpeg was not found."
        self.project: Project | None = None
        self.media: MediaInfo | None = None
        self.keyframes: list[float] = []
        self.undo_stack = UndoStack()
        self.selected_id = ""
        self.playhead = 0.0
        self.playing = False
        self.rate = 1.0
        self.poster: QImage | None = None
        self.frame: QImage | None = None
        self.exporting = False
        self.export_fraction = 0.0
        self.export_status = ""
        self.last_output = ""
        self.runner: fr.ExportRunner | None = None
        self.update_status = ""
        self.export_path_override = ""          # tests: export without a file dialog
        self.bridge = Bridge()
        self.bridge.progress.connect(self._on_progress, Qt.QueuedConnection)
        self.bridge.finished.connect(self._on_finished, Qt.QueuedConnection)
        self.bridge.caps_ready.connect(self._on_caps, Qt.QueuedConnection)
        self.bridge.update_done.connect(self._on_update_result, Qt.QueuedConnection)
        self.player = None
        if with_player:
            self._make_player()
        self.setAcceptDrops(True)
        self._shortcuts()
        self.build()
        if self.tools is not None and startup_checks:
            self.start_caps_probe()
        if startup_checks and self.settings.check_updates_on_start:
            QTimer.singleShot(1500, lambda: self.check_updates(manual=False))

    # ---- player --------------------------------------------------------------------------------
    def _make_player(self):
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
        except ImportError:
            return
        self.player = QMediaPlayer(self)
        self.audio_out = QAudioOutput(self)
        self.audio_out.setVolume(self.settings.volume / 100)
        self.audio_out.setMuted(self.settings.muted)
        self.player.setAudioOutput(self.audio_out)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._on_frame)
        self.player.positionChanged.connect(self._on_position)
        self.player.playbackStateChanged.connect(self._on_play_state)

    def _on_frame(self, frame):
        if frame.isValid():
            img = frame.toImage()
            if not img.isNull():
                self.frame = img
                page = self.pages.get("edit")
                if page is not None:
                    page.video.update()

    def _on_position(self, ms: int):
        if self.playing:
            self.playhead = ms / 1000.0
            page = self.pages.get("edit")
            if page is not None:
                page.refresh_time()

    def _on_play_state(self, state):
        from PySide6.QtMultimedia import QMediaPlayer
        self.playing = state == QMediaPlayer.PlayingState
        page = self.pages.get("edit")
        if page is not None:
            page.refresh_time()

    def current_frame(self) -> QImage | None:
        return self.frame if self.frame is not None else self.poster

    @property
    def duration(self) -> float:
        return self.media.duration_s if self.media else 0.0

    # ---- shell hooks ---------------------------------------------------------------------------
    def nav_items(self):
        return [NavItem("edit", "cut", "Quick Cut", lambda: EditorPage(self)),
                NavItem(SETTINGS, "settings", "Settings", None, bottom=True),
                NavItem("about", "info", "About", lambda: AboutPage(self), bottom=True)]

    def settings_sections(self):
        return settings_pages.sections(self)

    def sidebar_footer(self):
        return label(f"v{APP_VERSION} · offline unless you ask", "faint")

    def preview_text(self):
        return PreviewText("Grove gathering.mp4", "9:16 · Blurred background · NVENC", "Lossless", "Export")

    def title_roles(self) -> tuple[str, str]:
        return TITLE_ROLES.get(manager().appearance.theme, DEFAULT_TITLE_ROLES)

    def on_built(self):
        tb = getattr(self, "titlebar", None)
        if tb is not None and hasattr(getattr(tb, "title", None), "first_role"):
            tb.title.first_role, tb.title.second_role = self.title_roles()
            tb.title._refresh()

    def refresh_pages(self):
        for key in ("edit", "about"):
            page = self.pages.get(key)
            if page is not None and hasattr(page, "refresh"):
                page.refresh()

    def _shortcuts(self):
        def sc(keys, fn):
            for k in (keys if isinstance(keys, (list, tuple)) else [keys]):
                s = QShortcut(QKeySequence(k), self)
                s.setContext(Qt.WindowShortcut)
                s.activated.connect(fn)
        sc("Space", self.toggle_play)
        sc("K", self.pause)
        sc("L", self.shuttle_forward)
        sc("J", self.shuttle_back)
        sc("Left", lambda: self.step_frames(-1))
        sc("Right", lambda: self.step_frames(1))
        sc("I", self.mark_in)
        sc("O", self.mark_out)
        sc("S", self.split_here)
        sc("Ctrl+Z", self.undo)
        sc(["Ctrl+Y", "Ctrl+Shift+Z"], self.redo)
        sc("Ctrl+O", self.open_video_dialog)
        sc("Ctrl+S", self.save_project_dialog)
        sc("Ctrl+E", self.export_dialog)
        sc("Delete", lambda: self.delete_segment(self.selected_id) if self.selected_id else None)

    # ---- capabilities --------------------------------------------------------------------------
    def start_caps_probe(self, force: bool = False):
        tools = self.tools

        def work():
            try:
                return fr.probe_capabilities(tools, force=force)
            except Exception as exc:  # noqa: BLE001
                return exc
        threading.Thread(target=lambda: self.bridge.caps_ready.emit(work()), daemon=True).start()

    def _on_caps(self, result):
        if isinstance(result, Exception):
            self.caps = None
            self.caps_status = f"Could not test ffmpeg: {result}"
        else:
            self.caps = result
            best = result.best_video()
            hw = [e for e in result.encoders_working if e in fr.HW_ENCODERS]
            self.caps_status = (f"Best video encoder: {fr.encoder_label(best)}" +
                                (f" · GPU encoders that work: {', '.join(hw)}" if hw else " · no GPU encoder answered"))
        self.refresh_pages()
        self.rebuild_settings_status()

    def rebuild_settings_status(self):
        lb = getattr(self, "w_caps", None)
        try:
            if lb is not None:
                lb.setText(self.caps_text())
        except RuntimeError:
            pass

    def caps_text(self) -> str:
        if self.tools is None:
            return "ffmpeg was not found. The installer and portable zip include it."
        lines = [f"{self.tools.ffmpeg}", f"Found via: {self.tools.source}"]
        if self.caps:
            lines.append(("LGPL build" if self.caps.lgpl else "GPL build you added yourself") + " · " +
                         self.caps.version.replace("ffmpeg version ", ""))
            lines.append(self.caps_status)
            lines.append("Working encoders: " + ", ".join(self.caps.encoders_working))
        else:
            lines.append(self.caps_status)
        return "\n".join(lines)

    def encoder_text(self, lossless: bool) -> str:
        if self.project is None:
            return ""
        preset = PRESETS.get(self.project.preset)
        if preset and preset.kind == "audio":
            return "Encoder: AAC audio (built into ffmpeg)"
        if lossless:
            return "Encoder: none needed. The original streams are copied as they are."
        if self.caps is None:
            return "Encoder: " + self.caps_status
        return "Encoder: " + fr.encoder_label(self.caps.best_video())

    # ---- opening ---------------------------------------------------------------------------------
    def file_caption(self) -> str:
        if self.media is None:
            return "Open a video, or drop one anywhere on this window. Nothing leaves your PC."
        name = os.path.basename(self.media.path)
        proj = f" · project {os.path.basename(self.project.path)}" if self.project and self.project.path else ""
        return f"{name} · {fmt_time(self.media.duration_s)} · {self.media.summary()}{proj}"

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.open_any(paths[0])
            e.acceptProposedAction()

    def open_any(self, path: str) -> bool:
        if path.lower().endswith((EXTENSION, LEGACY_EXTENSION)):
            return self.open_project(path)
        return self.open_video(path)

    def open_video_dialog(self):
        if not self.interactive:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open a video", self.settings.last_dir or os.path.expanduser("~"),
                                              VIDEO_FILTER)
        if path:
            self.open_video(path)

    def open_project_dialog(self):
        if not self.interactive:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open a TekCut project", self.settings.last_dir or
                                              os.path.expanduser("~"), PROJECT_FILTER)
        if path:
            self.open_project(path)

    def _load_media(self, path: str) -> MediaInfo | None:
        if self.tools is None:
            self.show_message("ffmpeg is missing", "TekCut needs its ffmpeg to read videos. Reinstall, or put "
                              "ffmpeg next to TekCut.")
            return None
        try:
            return probe_media(path, self.tools)
        except ProbeError as exc:
            self.show_message("Can't open this file", str(exc))
            return None

    def open_video(self, path: str, project: Project | None = None) -> bool:
        info = self._load_media(path)
        if info is None:
            return False
        if self.exporting:
            self.show_message("Export running", "Wait for the export to finish (or cancel it) first.")
            return False
        self.media = info
        self.project = project or Project.for_media(path, info.duration_s)
        if project is None:
            self.project.snap_to_keyframes = self.settings.snap_to_keyframes
            self.project.preset = self.settings.default_preset if self.settings.default_preset in PRESETS else \
                "lossless-copy"
        self.undo_stack.clear()
        self.selected_id = self.project.segments[0].id if self.project.segments else ""
        self.playhead = 0.0
        self.keyframes = []
        self.frame = None
        self.poster = None
        self.export_fraction = 0.0
        self.export_status = ""
        self.settings.last_dir = os.path.dirname(os.path.abspath(path))
        self._save_settings()
        self._load_poster(path, info)
        self._load_keyframes(path)
        if self.player is not None:
            self.player.setSource(QUrl.fromLocalFile(os.path.abspath(path)))
            self.player.pause()
        self.rebuild()
        return True

    def open_project(self, path: str) -> bool:
        try:
            proj = Project.load(path)
        except ProjectError as exc:
            self.show_message("Can't open this project", str(exc))
            return False
        if not proj.sources:
            self.show_message("Empty project", "This project has no video in it.")
            return False
        src = proj.sources[0].path
        if not os.path.isfile(src):
            self.show_message("Video not found", f"The project's video is missing:\n{src}")
            return False
        return self.open_video(src, project=proj)

    def _load_poster(self, path: str, info: MediaInfo, sync: bool = False):
        if not info.has_video or self.tools is None:
            return
        tools = self.tools
        out = os.path.join(tempfile.gettempdir(), f"tekcut-poster-{os.getpid()}.png")
        at = min(1.0, info.duration_s / 3) if info.duration_s else 0

        def work():
            fr.run(tools.ffmpeg, ["-v", "error", "-ss", f"{at:.3f}", "-i", path, "-frames:v", "1", "-vf",
                                  "scale=1280:-2", "-y", out], timeout=30)
            img = QImage(out)
            try:
                os.unlink(out)
            except OSError:
                pass
            return img

        def done(img):
            if isinstance(img, QImage) and not img.isNull() and self.media and self.media.path == path:
                self.poster = img
                page = self.pages.get("edit")
                if page is not None:
                    page.video.update()
        if sync:
            done(work())
        else:
            run_task(work, on_done=done)

    def _load_keyframes(self, path: str, sync: bool = False):
        if self.tools is None or not (self.media and self.media.has_video):
            return
        tools = self.tools

        def done(kfs):
            if isinstance(kfs, list) and self.media and self.media.path == path:
                self.keyframes = kfs
                self.refresh_pages()
        if sync:
            done(probe_keyframes(path, tools))
        else:
            run_task(probe_keyframes, path, tools, on_done=done, on_failed=lambda _e: None)

    # ---- project state ----------------------------------------------------------------------------
    def lossless_state(self) -> tuple[bool, list[str]]:
        if self.project is None or self.media is None:
            return False, []
        try:
            return compiler.analyze_lossless(self.project, self.media, self.project.preset, self.keyframes or None)
        except (ValueError, KeyError) as exc:
            return False, [str(exc)]

    def _change(self, fn, *args, refresh: bool = True):
        """Run one edit with an undo checkpoint. Errors become a short message, not a crash."""
        if self.project is None:
            return None
        before = self.project.snapshot()
        try:
            result = fn(*args)
        except ProjectError as exc:
            self.project.restore(before)
            self.show_toast("Can't do that", str(exc))
            return None
        if self.project.snapshot() != before:
            self.undo_stack.checkpoint(before)
        if refresh:
            self.refresh_pages()
        return result

    def _snap(self, t: float) -> float:
        if self.project and self.project.snap_to_keyframes and self.keyframes:
            return nearest_keyframe(self.keyframes, t)
        return t

    def _target_segment(self):
        if self.project is None or not self.project.segments:
            return None
        if self.selected_id:
            try:
                return self.project.segment(self.selected_id)
            except ProjectError:
                pass
        return self.project.segment_at(self.playhead) or self.project.segments[0]

    def mark_in(self):
        seg = self._target_segment()
        if seg is not None:
            self.selected_id = seg.id
            self._change(self.project.set_in, seg.id, self._snap(self.playhead))

    def mark_out(self):
        seg = self._target_segment()
        if seg is not None:
            self.selected_id = seg.id
            t = self.playhead if not (self.project.snap_to_keyframes and self.keyframes) else self._snap(self.playhead)
            self._change(self.project.set_out, seg.id, t)

    def split_here(self):
        if self.project is None:
            return
        t = self._snap(self.playhead)
        res = self._change(self.project.split_at, t)
        if res is None:
            self.show_toast("Nothing to split", "Move the playhead inside a segment (not right at its edge).")
        else:
            self.selected_id = res[1].id
            self.refresh_pages()

    def toggle_segment(self, gid: str, on: bool):
        self._change(self.project.toggle, gid, on)

    def move_segment(self, gid: str, delta: int):
        self._change(self.project.move, gid, delta)

    def delete_segment(self, gid: str):
        if self.project is None or not gid:
            return
        self._change(self.project.remove, gid, refresh=False)
        if self.selected_id == gid:
            self.selected_id = self.project.segments[0].id if self.project.segments else ""
        self.refresh_pages()

    def select_segment(self, gid: str, seek: bool = False):
        self.selected_id = gid
        if seek and self.project is not None:
            self.seek(self.project.segment(gid).start_s)
        self.refresh_pages()

    def set_snap(self, on: bool):
        if self.project is not None:
            self._change(setattr, self.project, "snap_to_keyframes", bool(on))
        self.settings.snap_to_keyframes = bool(on)
        self._save_settings()

    def set_preset(self, pid: str):
        if self.project is not None and pid in PRESETS:
            self._change(setattr, self.project, "preset", pid)

    def set_aspect(self, aspect: str):
        if self.project is not None:
            self._change(setattr, self.project, "aspect", aspect)

    def set_fit(self, fit: str):
        if self.project is not None:
            self._change(setattr, self.project, "fit", fit)

    def set_anchor(self, a: float):
        if self.project is not None and abs(self.project.crop_anchor - a) > 1e-6:
            self._change(setattr, self.project, "crop_anchor", max(0.0, min(1.0, a)))

    def undo(self):
        if self.project is None:
            return
        snap = self.undo_stack.undo(self.project.snapshot())
        if snap is not None:
            self.project.restore(snap)
            self.rebuild()

    def redo(self):
        if self.project is None:
            return
        snap = self.undo_stack.redo(self.project.snapshot())
        if snap is not None:
            self.project.restore(snap)
            self.rebuild()

    def save_project_dialog(self):
        if self.project is None:
            return
        path = self.project.path
        if self.interactive:
            start = path or os.path.splitext(self.media.path)[0] + EXTENSION
            path, _ = QFileDialog.getSaveFileName(self, "Save project", start, PROJECT_FILTER)
        if path:
            self.save_project(path)

    def save_project(self, path: str) -> str:
        try:
            out = self.project.save(path)
        except (OSError, ProjectError) as exc:
            self.show_message("Could not save", str(exc))
            return ""
        self.show_toast("Project saved", str(out))
        self.refresh_pages()
        return str(out)

    # ---- transport --------------------------------------------------------------------------------
    def seek(self, t: float):
        self.playhead = max(0.0, min(self.duration, float(t)))
        if self.player is not None and self.media is not None:
            self.player.setPosition(int(self.playhead * 1000))
        page = self.pages.get("edit")
        if page is not None:
            page.refresh_time()

    def toggle_play(self):
        if self.player is None or self.media is None:
            return
        if self.playing:
            self.pause()
        else:
            self.rate = 1.0
            self.player.setPlaybackRate(1.0)
            self.player.setPosition(int(self.playhead * 1000))
            self.player.play()

    def pause(self):
        if self.player is not None:
            self.player.pause()
            self.playhead = self.player.position() / 1000.0 if self.media else 0.0
        self.rate = 1.0
        page = self.pages.get("edit")
        if page is not None:
            page.refresh_time()

    def shuttle_forward(self):
        if self.player is None or self.media is None:
            return
        if self.playing:
            self.rate = min(4.0, self.rate * 2)
        else:
            self.rate = 1.0
            self.player.setPosition(int(self.playhead * 1000))
            self.player.play()
        self.player.setPlaybackRate(self.rate)

    def shuttle_back(self):
        """J: reverse playback is not available in the preview engine, so J jumps back one second per press."""
        if self.media is None:
            return
        if self.playing:
            self.pause()
        self.seek(self.playhead - 1.0)

    def step_frames(self, n: int):
        if self.media is None:
            return
        if self.playing:
            self.pause()
        fps = self.media.fps or 30.0
        self.seek(self.playhead + n / fps)

    def toggle_mute(self):
        self.settings.muted = not self.settings.muted
        if self.player is not None:
            self.audio_out.setMuted(self.settings.muted)
        page = self.pages.get("edit")
        if page is not None:
            page.b_mute.set_icon_name("mute" if self.settings.muted else "volume")
        self._save_settings()

    def set_volume(self, v: int):
        self.settings.volume = int(v)
        if self.player is not None:
            self.audio_out.setVolume(v / 100)
        self._save_settings()

    # ---- export -----------------------------------------------------------------------------------
    def suggested_output(self) -> str:
        return compiler.default_output_name(self.media.path, self.project.preset, self.project.aspect)

    def export_dialog(self):
        if self.project is None or self.exporting:
            return
        path = self.export_path_override
        if not path and self.interactive:
            sug = self.suggested_output()
            path, _ = QFileDialog.getSaveFileName(self, "Export to", sug, "All files (*)")
        if path:
            self.start_export(path)

    def start_export(self, path: str) -> bool:
        if self.tools is None:
            self.show_message("ffmpeg is missing", "TekCut needs its ffmpeg to export.")
            return False
        try:
            plan = compiler.compile_export(self.project, self.media, self.project.preset, path, caps=self.caps,
                                           keyframes=self.keyframes or None)
        except ValueError as exc:
            self.show_message("Can't export yet", str(exc))
            return False
        self.exporting = True
        self.export_fraction = 0.0
        self.export_status = "Lossless copy…" if plan.lossless else f"Re-encoding with {fr.encoder_label(plan.encoder)}…"
        self.runner = fr.ExportRunner(self.tools, plan.steps, plan.output, inputs=plan.inputs, cleanup=plan.cleanup,
                                      on_progress=self.bridge.progress.emit)
        runner = self.runner

        def work():
            try:
                out = runner.run()
                self.bridge.finished.emit(str(out), None)
            except Exception as exc:  # noqa: BLE001
                self.bridge.finished.emit(None, exc)
        threading.Thread(target=work, daemon=True).start()
        self.refresh_pages()
        return True

    def cancel_export(self):
        if self.runner is not None:
            self.runner.cancel()
            self.export_status = "Cancelling…"
            self.refresh_pages()

    def _on_progress(self, p):
        self.export_fraction = p.fraction
        eta = f" · about {p.eta_s:.0f} s left" if p.eta_s else ""
        speed = f" · {p.speed}" if p.speed and p.speed != "N/A" else ""
        self.export_status = f"{int(p.fraction * 100)}%{eta}{speed}"
        page = self.pages.get("edit")
        if page is not None:
            page.progress.setVisible(True)
            page.progress.setValue(round(p.fraction * 1000))
            page.status.setText(self.export_status)

    def _on_finished(self, out, err):
        self.exporting = False
        self.runner = None
        if err is None:
            self.export_fraction = 1.0
            self.last_output = out
            self.export_status = f"Saved: {out}"
            self.show_toast("Export finished", os.path.basename(out),
                            actions=[("Open folder", "primary", lambda: self.open_path(os.path.dirname(out))), ("OK", None, None)])
        elif isinstance(err, fr.ExportCancelled):
            self.export_fraction = 0.0
            self.export_status = "Cancelled. The unfinished file was removed."
        else:
            self.export_fraction = 0.0
            self.export_status = f"Export failed: {err}"
            self.show_message("Export failed", f"{err}\n\nThe full command is in the export log.")
        self.refresh_pages()

    def open_log(self):
        p = export_log_path()
        if not p.exists():
            p.write_text("TekCut export log (stays on this PC)\n", encoding="utf-8")
        self.open_path(str(p))

    # ---- settings / about helpers -----------------------------------------------------------------
    def _save_settings(self):
        try:
            self.settings.save()
        except OSError:
            pass

    def update_setting(self, **changes):
        for k, v in changes.items():
            setattr(self.settings, k, v)
        self._save_settings()

    def about_info(self) -> dict:
        scr = QGuiApplication.primaryScreen()
        disp = ""
        if scr is not None:
            g = scr.geometry()
            dpr = scr.devicePixelRatio()
            disp = f"{round(g.width() * dpr)}×{round(g.height() * dpr)} at {round(dpr * 100)}%"
        return {"ffmpeg": self.caps_text(), "settings": str(config_dir()), "display": disp}

    def copy_details(self):
        info = self.about_info()
        text = f"{APP_NAME} {APP_VERSION}\n" + "\n".join(f"{k}: {v}" for k, v in info.items())
        QGuiApplication.clipboard().setText(text)
        self.show_toast("Copied", "Version and system details are on the clipboard.")

    def check_updates(self, manual: bool = True):
        """The ONLY network action in TekCut: one GET to GitHub's public releases API, when you ask."""
        self.update_status = "Checking GitHub…"
        self.rebuild_update_status()
        threading.Thread(target=lambda: self.bridge.update_done.emit(updates.check_latest(), manual),
                         daemon=True).start()

    def rebuild_update_status(self):
        lb = getattr(self, "w_update_status", None)
        try:
            if lb is not None:
                lb.setText(self.update_status)
        except RuntimeError:
            pass

    def _on_update_result(self, res, manual: bool):
        self.update_status = res.message
        self.rebuild_update_status()
        if res.update_available:
            self.show_toast("Update available", res.message, actions=[("Open release page", "primary",
                                                                        lambda: self.open_url(res.url)), ("Later", None, None)])
        elif manual:
            self.show_toast("Updates", res.message)

    def closeEvent(self, e):
        if self.runner is not None:
            self.runner.cancel()
        if self.player is not None:
            self.player.stop()
        self.settings.window_zoomed = self.isMaximized()
        self._save_settings()
        super().closeEvent(e)
