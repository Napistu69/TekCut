"""Shared fixtures. Real ffmpeg tests use TEKSTUDIO_FFMPEG_DIR (CI: the pinned LGPL build) or whatever TekStudio finds.
Test clips are made by ffmpeg on the spot (testsrc2 + sine), so nothing is downloaded."""
from __future__ import annotations

import os
import subprocess

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def _config_dir(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("TEKSTUDIO_CONFIG_DIR", str(tmp_path_factory.mktemp("cfg")))


@pytest.fixture(scope="session")
def tools():
    from tekstudio.core import ffmpeg_runner as fr
    t = fr.locate()
    if t is None:
        pytest.skip("ffmpeg not available")
    return t


@pytest.fixture(scope="session")
def caps(tools, tmp_path_factory):
    from tekstudio.core import ffmpeg_runner as fr
    return fr.probe_capabilities(tools, cache_dir=tmp_path_factory.mktemp("caps"))


def _make(tools, out, *, size="640x360", dur=6, fps=30, gop=30, audio=True, bframes=False):
    from tekstudio.core import ffmpeg_runner as fr
    enc = None
    for cand in (("mpeg4",) if bframes else ("libopenh264", "libx264", "mpeg4")):
        if fr.test_encoder(tools, cand):
            enc = cand
            break
    args = ["-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={size}:r={fps}:d={dur}"]
    if audio:
        args += ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={dur}"]
    args += ["-c:v", enc, "-g", str(gop), "-pix_fmt", "yuv420p"]
    args += ["-b:v", "1M"] if enc != "mpeg4" else ["-q:v", "4"]
    if bframes:
        args += ["-bf", "2"]          # like x264/phone footage: frames stored out of display order
    if audio:
        args += ["-c:a", "aac", "-shortest"]
    args += ["-y", str(out)]
    p = fr.run(tools.ffmpeg, args, timeout=120)
    assert p.returncode == 0, p.stderr
    return str(out)


@pytest.fixture(scope="session")
def clip(tools, tmp_path_factory):
    return _make(tools, tmp_path_factory.mktemp("media") / "clip.mp4")


@pytest.fixture(scope="session")
def long_clip(tools, tmp_path_factory):
    return _make(tools, tmp_path_factory.mktemp("media") / "long.mp4", size="1280x720", dur=40)


@pytest.fixture(scope="session")
def silent_clip(tools, tmp_path_factory):
    return _make(tools, tmp_path_factory.mktemp("media") / "silent.mp4", audio=False, dur=3)


def ffprobe_json(tools, path):
    import json
    from tekstudio.core import ffmpeg_runner as fr
    p = fr.run(tools.ffprobe, ["-v", "error", "-print_format", "json", "-show_format", "-show_streams", "-i", str(path)])
    return json.loads(p.stdout)


@pytest.fixture(scope="session")
def bframe_clip(tools, tmp_path_factory):
    """6 s clip with B-frames (built with the LGPL mpeg4 encoder, so every CI machine has it)."""
    return _make(tools, tmp_path_factory.mktemp("media") / "bframes.mp4", bframes=True)
