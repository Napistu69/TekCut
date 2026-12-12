"""Licence and offline audit: what TekStudio depends on, where it can reach the network, and its self-check."""
from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "tekstudio"
NETWORK_MODULES = {"urllib", "urllib.request", "http", "http.client", "socket", "requests", "httpx", "aiohttp",
                   "ftplib", "smtplib", "websocket", "websockets", "PySide6.QtNetwork", "PySide6.QtWebEngineCore"}
ALLOWED_NETWORK_FILE = SRC / "updates.py"
COPYLEFT = re.compile(r"\b(A?GPL|SSPL|AGPL)\b(?!.*(LGPL|Lesser))", re.I)


def imports_of(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
            out |= {f"{node.module}.{a.name}" for a in node.names}
    return out


def test_no_network_code_outside_updates():
    offenders = []
    for f in SRC.rglob("*.py"):
        if f == ALLOWED_NETWORK_FILE:
            continue
        hits = {m for m in imports_of(f) if m in NETWORK_MODULES or m.split(".")[0] in {"requests", "httpx", "aiohttp"}}
        if hits:
            offenders.append(f"{f.relative_to(ROOT)}: {sorted(hits)}")
    assert not offenders, offenders


def test_update_check_only_runs_when_asked():
    from tekstudio.settings import Settings
    assert Settings().check_updates_on_start is False
    win_src = (SRC / "gui" / "window.py").read_text(encoding="utf-8")
    assert "if startup_checks and self.settings.check_updates_on_start" in win_src


def test_requirements_have_no_copyleft_packages():
    allowed = {"pyside6-essentials", "pyside6-addons", "pyinstaller", "pytest"}
    for req in ("requirements.txt", "requirements-build.txt"):
        for line in (ROOT / req).read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            if not line or line.startswith("-r"):
                continue
            name = re.split(r"[=<>~!\[ ]", line)[0].lower()
            assert name in allowed, f"{req}: unexpected dependency {name}"


def test_installed_runtime_licences_are_lgpl_or_permissive():
    from importlib import metadata
    for dist in ("PySide6_Essentials", "PySide6_Addons", "shiboken6"):
        try:
            md = metadata.metadata(dist)
        except metadata.PackageNotFoundError:
            pytest.skip(f"{dist} not installed")
        text = " ".join([md.get("License", "") or "", md.get("License-Expression", "") or ""] +
                        (md.get_all("Classifier") or []))
        assert "LGPL" in text or "Lesser" in text, f"{dist}: {text[:200]}"


def test_no_gpl_python_modules_imported():
    banned = {"mutagen", "av", "moviepy", "ultralytics", "mpv", "PyQt5", "PyQt6"}
    for f in SRC.rglob("*.py"):
        assert not ({m.split(".")[0] for m in imports_of(f)} & banned), f


def test_licence_files():
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    for word in ("FFmpeg", "LGPL", "PySide6", "Qt"):
        assert word in notices


def test_spec_is_onedir_and_excludes_gpl_qt():
    spec = (ROOT / "tekstudio.spec").read_text(encoding="utf-8")
    assert "onefile" not in spec.lower() and "COLLECT(" in spec
    for mod in ("QtCharts", "QtDataVisualization", "QtGraphs", "QtVirtualKeyboard", "QtQuick3D", "Qt3D", "QtCoap",
                "QtMqtt", "QtOpcUa"):
        assert mod in spec


def test_spec_keeps_what_the_preview_player_needs():
    """Qt Multimedia links Qt6Network; dropping that DLL would break the preview in the Windows build."""
    spec = (ROOT / "tekstudio.spec").read_text(encoding="utf-8")
    drop = re.search(r"DROP_FILES = \{([^}]*)\}", spec).group(1).lower()
    assert "network" not in drop and "multimedia" not in drop and "ffmpeg" not in drop
    assert '"PySide6.QtMultimedia"' in spec


def test_ffmpeg_build_is_lgpl_when_required(tools):
    from tekstudio.core import ffmpeg_runner as fr
    rep = fr.license_report(tools)
    if os.environ.get("TEKSTUDIO_REQUIRE_LGPL") == "1" or tools.source in ("bundled", "vendor"):
        assert rep["lgpl"], rep
    else:
        pytest.skip(f"ffmpeg from {tools.source} is not the shipped build")


def test_diagnose_exits_zero(tools):
    env = dict(os.environ)
    p = subprocess.run([sys.executable, "-m", "tekstudio", "--diagnose"], capture_output=True, text=True, env=env,
                       timeout=180, cwd=ROOT)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    assert '"ok": true' in p.stdout


def test_windows_frameless_fix_sets_border_and_corner():
    from tekstudio.gui.theme import mica

    class FakeDwm:
        def __init__(self):
            self.calls = []

        def DwmSetWindowAttribute(self, h, attr, ref, size):  # noqa: N802
            self.calls.append(attr)
            return 0
    dwm = FakeDwm()
    out = mica.frameless_fix(1234, dwm=dwm)
    assert dwm.calls == [mica.DWMWA_BORDER_COLOR, mica.DWMWA_WINDOW_CORNER_PREFERENCE]
    assert out == {34: 0, 33: 0}

def test_export_works_with_network_switched_off(tools, clip, tmp_path):
    """Run a real cut inside a network namespace with no network at all (Linux, where unshare is allowed)."""
    import shutil
    if not sys.platform.startswith("linux") or not shutil.which("unshare"):
        pytest.skip("needs Linux unshare")
    if subprocess.run(["unshare", "-rn", "true"], capture_output=True).returncode != 0:
        pytest.skip("unprivileged network namespaces are not allowed here")
    out = tmp_path / "offline.mp4"
    p = subprocess.run(["unshare", "-rn", sys.executable, "-m", "tekstudio", "cut", clip, "--start", "0", "--end", "3",
                        "--preset", "shorts-reels-1080x1920", "-o", str(out), "-q"], capture_output=True, text=True,
                       timeout=240, env=dict(os.environ))
    assert p.returncode == 0, p.stdout + p.stderr
    assert out.stat().st_size > 1000
