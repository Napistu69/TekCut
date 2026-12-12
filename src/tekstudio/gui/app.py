"""Start TekStudio: the Qt application, the glass look (appearance.json) and the main window.

    TekStudio.exe [video-or-project]
    TekStudio.exe --diagnose [out.json]                         no-window self-check (handled in entry.py)
    TekStudio.exe --smoke-screenshot out.png [--theme jungle] [--size 1440x900] [--reframe] [--settings]
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

from .. import APP_NAME, APP_USER_MODEL_ID, APP_VERSION


def set_windows_app_id() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:  # noqa: BLE001  (cosmetic only)
        pass


def _opt(argv: list[str], name: str, default: str | None = None) -> str | None:
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


def make_app(argv: list[str]):
    # Crisp 4K: Qt 6 is per-monitor DPI aware; keep fractional scale factors (150 %) exact instead of rounding.
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication([sys.argv[0] if sys.argv else APP_NAME])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("TekTribe")
    app.setStyle("Fusion")
    return app


def demo_clip(tools, folder: str) -> str:
    """12 s 1920x1080 test pattern with a tone, keyframe every 2 s (for screenshots and the smoke test)."""
    from ..core import ffmpeg_runner as fr
    out = os.path.join(folder, "Grove gathering.mp4")
    caps_enc = "libopenh264"
    p = fr.run(tools.ffmpeg, ["-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=12", "-f", "lavfi",
                              "-i", "sine=frequency=330:sample_rate=48000:duration=12", "-c:v", caps_enc, "-g", "60",
                              "-b:v", "4M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "-y", out], timeout=120)
    if p.returncode != 0:
        p = fr.run(tools.ffmpeg, ["-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=12", "-f", "lavfi",
                                  "-i", "sine=frequency=330:sample_rate=48000:duration=12", "-c:v", "mpeg4", "-g", "60",
                                  "-q:v", "4", "-c:a", "aac", "-shortest", "-y", out], timeout=120)
    return out


def smoke_screenshot(argv: list[str]) -> int:
    out = _opt(argv, "--smoke-screenshot")
    theme = _opt(argv, "--theme", "ember")
    size = _opt(argv, "--size", "1440x900")
    w, h = (int(x) for x in size.lower().split("x"))
    os.environ.setdefault("TEKSTUDIO_CONFIG_DIR", tempfile.mkdtemp(prefix="tekstudio-smoke-"))
    app = make_app(argv)
    from .theme import Appearance, ThemeManager, set_manager
    from .theme.manager import manager
    from .theme.wheel import install_wheel_router
    set_manager(ThemeManager(Appearance(theme=theme), None))
    manager().apply(app)
    install_wheel_router()
    from ..core import ffmpeg_runner as fr
    from ..settings import Settings
    from .window import StudioWindow, asset_path
    from PySide6.QtGui import QIcon
    if os.path.isfile(asset_path("icon.png")):
        app.setWindowIcon(QIcon(asset_path("icon.png")))

    def pump(secs=0.2):
        end = time.monotonic() + secs
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.01)

    win = StudioWindow(Settings(path=os.path.join(os.environ["TEKSTUDIO_CONFIG_DIR"], "settings.json")),
                       interactive=False, startup_checks=False, with_player=False)
    win.resize(w, h)
    win.show()
    pump(0.3)
    if win.tools is not None:
        win.caps = fr.probe_capabilities(win.tools)
        win._on_caps(win.caps)
        clip = demo_clip(win.tools, os.environ["TEKSTUDIO_CONFIG_DIR"])
        win.open_video(clip)
        win._load_poster(clip, win.media, sync=True)
        win._load_keyframes(clip, sync=True)
        win.seek(4.0)
        win.split_here()
        win.seek(8.0)
        win.split_here()
        mid = win.project.segments[1].id
        win.toggle_segment(mid, False)
        win.select_segment(win.project.segments[2].id)
        win.seek(9.3)
        if "--reframe" in argv:
            win.set_preset("shorts-reels-1080x1920")
            win.set_fit("blur_bg")
        win.rebuild()
        pump(0.4)
    if "--settings" in argv:
        win.open_settings("appearance")
        pump(0.3)
    if "--about" in argv:
        win.navigate("about")
        pump(0.3)
    pump(0.5)
    img = win.grab()
    ok = img.save(out)
    print(f"{'wrote' if ok else 'FAILED to write'} {out} ({img.width()}x{img.height()}, dpr {img.devicePixelRatio():g})")
    win.close()
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--smoke-screenshot" in argv:
        return smoke_screenshot(argv)
    set_windows_app_id()
    app = make_app(argv)
    from PySide6.QtGui import QIcon
    from ..core.paths import config_dir
    from ..settings import Settings
    from .theme.manager import install
    from .theme.wheel import install_wheel_router
    from .window import StudioWindow, asset_path
    if os.path.isfile(asset_path("icon.png")):
        app.setWindowIcon(QIcon(asset_path("icon.png")))
    settings = Settings.load()
    install(config_dir())
    install_wheel_router()
    win = StudioWindow(settings)
    if settings.window_zoomed:
        win.showMaximized()
    else:
        win.show()
    files = [a for a in argv if not a.startswith("--") and os.path.exists(a)]
    if files:
        win.open_any(files[0])
    return app.exec()
