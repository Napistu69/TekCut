"""Offscreen GUI smoke tests: themes, title, layout, editing through the window, screenshots."""
from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    a = QApplication.instance() or QApplication([])
    a.setStyle("Fusion")
    return a


def pump(app, secs=0.2):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def make_window(app, theme="ember", tmp=None):
    from tekstudio.gui.theme import Appearance, ThemeManager, set_manager
    from tekstudio.gui.theme.manager import manager
    from tekstudio.gui.window import StudioWindow
    from tekstudio.settings import Settings
    set_manager(ThemeManager(Appearance(theme=theme), None))
    manager().apply(app)
    win = StudioWindow(Settings(path=os.path.join(tmp, "s.json")), interactive=False, startup_checks=False,
                       with_player=False)
    win.open_path = win.open_url = lambda *_: None
    win.resize(1440, 900)
    win.show()
    pump(app)
    return win


def test_themes_named_and_coloured():
    from tekstudio.gui.theme.palette import DEFAULT_THEME, THEMES, Appearance
    assert DEFAULT_THEME == "ember" and THEMES["ember"].label == "Ember"
    j = THEMES["jungle"]
    assert (j.text, j.accent, j.action, j.accent_fg) == ("#FFFFFF", "#005500", "#00FF7F", "#00FF7F")
    assert j.base_top == "#00AA00"
    assert THEMES["ember"].accent_fg == THEMES["ember"].accent
    assert Appearance.from_dict({"theme": "tektribe"}).theme == "ember"      # old saved key still works
    assert not any("TekTribe Ember" == t.label for t in THEMES.values())


def test_jungle_accent_text_is_readable():
    from tekstudio.gui.theme.colour import contrast
    from tekstudio.gui.theme.palette import THEMES
    j = THEMES["jungle"]
    assert contrast(j.accent_fg, "#003300") >= 4.5
    assert contrast(j.action_text, j.action) >= 4.5


@pytest.mark.parametrize("theme", ["ember", "jungle"])
def test_window_title_bar_and_split_title(app, tmp_path, theme):
    from tekstudio.gui.theme.manager import manager
    win = make_window(app, theme, str(tmp_path))
    assert win.titlebar.height() == round(34 * manager().base_px / 13)
    assert win.titlebar.title.parts() == ("Tek", "Studio")
    html = win.titlebar.title.text().lower()
    if theme == "ember":
        assert "#d9a441" in html and "#e5573b" in html
    else:
        assert "#00ff7f" in html
    win.navigate("about")
    pump(app)
    win.open_settings("appearance")
    pump(app)
    win.close()


def test_editing_through_the_window(app, tmp_path, clip, tools):
    win = make_window(app, "ember", str(tmp_path))
    assert win.open_video(clip)
    win._load_keyframes(clip, sync=True)
    assert win.keyframes and win.project.segments
    win.seek(2.4)
    win.split_here()                                  # snaps to keyframe 2.0
    assert [round(s.start_s, 2) for s in win.project.segments] == [0.0, 2.0]
    win.toggle_segment(win.project.segments[0].id, False)
    win.set_aspect("9:16")
    ok, reasons = win.lossless_state()
    assert not ok and "9:16" in reasons[0]
    win.undo()
    assert win.project.aspect == "source"
    assert win.lossless_state()[0]
    page = win.pages["edit"]
    assert page.aspect.sizeHint().width() <= page.aspect.width() + 2       # five shapes on one row
    win.export_path_override = str(tmp_path / "out.mp4")
    win.export_dialog()
    for _ in range(300):
        pump(app, 0.05)
        if not win.exporting:
            break
    assert os.path.isfile(tmp_path / "out.mp4"), win.export_status
    saved = win.save_project(str(tmp_path / "p.tekstudio"))
    assert saved.endswith(".tekstudio")
    win.close()


@pytest.mark.parametrize("theme,extra", [("ember", []), ("jungle", ["--reframe"])])
def test_smoke_screenshot(tmp_path, theme, extra, tools):
    out = tmp_path / f"smoke-{theme}.png"
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    p = subprocess.run([sys.executable, "-m", "tekstudio", "--smoke-screenshot", str(out), "--theme", theme, *extra],
                       capture_output=True, text=True, env=env, timeout=240)
    assert p.returncode == 0, p.stdout + p.stderr
    from PySide6.QtGui import QImage
    img = QImage(str(out))
    assert (img.width(), img.height()) == (1440, 900)
