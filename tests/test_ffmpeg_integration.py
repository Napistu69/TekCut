"""Real exports with real ffmpeg on synthetic clips."""
from __future__ import annotations

import threading
import time

import pytest

from conftest import ffprobe_json
from tekstudio.core import compiler
from tekstudio.core import ffmpeg_runner as fr
from tekstudio.core.media import probe_keyframes, probe_media
from tekstudio.core.project import Project


def run_plan(tools, plan, **kw):
    return fr.ExportRunner(tools, plan.steps, plan.output, inputs=plan.inputs, cleanup=plan.cleanup, **kw).run()


def dur(tools, path):
    return float(ffprobe_json(tools, path)["format"]["duration"])


def streams(tools, path):
    return ffprobe_json(tools, path)["streams"]


def test_probe_and_keyframes(tools, clip):
    m = probe_media(clip, tools)
    assert m.has_video and m.has_audio and (m.width, m.height) == (640, 360) and m.duration_s == pytest.approx(6, abs=0.1)
    kfs = probe_keyframes(clip, tools)
    assert kfs[:3] == pytest.approx([0.0, 1.0, 2.0], abs=0.05)


def test_capabilities_cached(tools, tmp_path):
    c = fr.probe_capabilities(tools, cache_dir=tmp_path)
    assert (tmp_path / "filters_available.json").is_file() and (tmp_path / "encoders_working.json").is_file()
    assert not c.missing_needed_filters() and c.best_video()
    assert fr.load_cached(tools, tmp_path).encoders_working == c.encoders_working


def test_lossless_trim_copies_streams(tools, caps, clip, tmp_path):
    m = probe_media(clip, tools)
    p = Project.for_media(clip, m.duration_s)
    p.set_in(p.segments[0].id, 1.0)
    p.set_out(p.segments[0].id, 3.0)
    out = run_plan(tools, compiler.compile_export(p, m, "lossless-copy", tmp_path / "trim.mp4", caps=caps))
    assert dur(tools, out) == pytest.approx(2.0, abs=0.1)
    assert streams(tools, out)[0]["codec_name"] == m.vcodec
    assert not [f for f in tmp_path.iterdir() if f.name.startswith(".")]


def test_multi_segment_merge_skips_disabled(tools, caps, clip, tmp_path):
    m = probe_media(clip, tools)
    p = Project.for_media(clip, m.duration_s)
    p.split_at(1.0)
    p.split_at(3.0)
    p.split_at(5.0)                    # [0-1] [1-3] [3-5] [5-6]
    p.toggle(p.segments[1].id, False)
    p.toggle(p.segments[3].id, False)
    plan = compiler.compile_export(p, m, "lossless-copy", tmp_path / "merge.mp4", caps=caps)
    assert plan.lossless
    out = run_plan(tools, plan)
    # x264/B-frame sources: up to ~0.1 s extra per joined part (see the B-frame test below)
    assert 2.95 <= dur(tools, out) <= 3.0 + 0.1 * 2


def test_lossless_trim_is_not_padded_on_bframe_video(tools, caps, bframe_clip, tmp_path):
    """Regression (macOS CI, x264 sources): -avoid_negative_ts make_zero made a 2 s MP4 cut 2.15-2.20 s long,
    by turning the audio pre-roll and B-frame delay into real playing time."""
    m = probe_media(bframe_clip, tools)
    p = Project.for_media(bframe_clip, m.duration_s)
    p.set_in(p.segments[0].id, 1.0)
    p.set_out(p.segments[0].id, 3.0)
    out = run_plan(tools, compiler.compile_export(p, m, "lossless-copy", tmp_path / "trim.mp4", caps=caps))
    assert dur(tools, out) == pytest.approx(2.0, abs=0.07)
    s = {x["codec_type"]: x for x in streams(tools, out)}
    assert abs(float(s["video"].get("start_time", 0)) - float(s["audio"].get("start_time", 0))) < 0.03


def test_lossless_merge_on_bframe_video_stays_close(tools, caps, bframe_clip, tmp_path):
    """Lossless joins of B-frame video can keep up to ~2 extra frames per part (they can't be cut without
    re-encoding); never more than that."""
    m = probe_media(bframe_clip, tools)
    p = Project.for_media(bframe_clip, m.duration_s)
    p.split_at(1.0)
    p.split_at(3.0)
    p.split_at(5.0)
    p.toggle(p.segments[1].id, False)
    p.toggle(p.segments[3].id, False)
    out = run_plan(tools, compiler.compile_export(p, m, "lossless-copy", tmp_path / "merge.mp4", caps=caps))
    assert 2.95 <= dur(tools, out) <= 3.0 + 0.1 * 2
    assert not [f for f in tmp_path.iterdir() if f.name.startswith(".")]      # work folder removed


@pytest.mark.parametrize("aspect,fit,size", [("9:16", "blur_bg", (1080, 1920)), ("1:1", "bars", (1080, 1080))])
def test_reframe_exports(tools, caps, clip, tmp_path, aspect, fit, size):
    m = probe_media(clip, tools)
    p = Project.for_media(clip, m.duration_s)
    p.split_at(2.0)
    p.aspect, p.fit = aspect, fit
    p.toggle(p.segments[1].id, False)
    plan = compiler.compile_export(p, m, "x-1080p", tmp_path / "r.mp4", caps=caps)
    out = run_plan(tools, plan)
    v = [s for s in streams(tools, out) if s["codec_type"] == "video"][0]
    assert (v["width"], v["height"]) == size and v["pix_fmt"] == "yuv420p"
    assert dur(tools, out) == pytest.approx(2.0, abs=0.15)


def test_audio_only_export(tools, caps, clip, tmp_path):
    m = probe_media(clip, tools)
    p = Project.for_media(clip, m.duration_s)
    p.set_out(p.segments[0].id, 2.5)
    out = run_plan(tools, compiler.compile_export(p, m, "audio-only", tmp_path / "a.m4a", caps=caps))
    st = streams(tools, out)
    assert [s["codec_type"] for s in st] == ["audio"] and st[0]["codec_name"] == "aac"
    assert dur(tools, out) == pytest.approx(2.5, abs=0.1)


def test_silent_source_gets_silent_track_for_social(tools, caps, silent_clip, tmp_path):
    m = probe_media(silent_clip, tools)
    p = Project.for_media(silent_clip, m.duration_s)
    out = run_plan(tools, compiler.compile_export(p, m, "small-share", tmp_path / "s.mp4", caps=caps))
    assert {s["codec_type"] for s in streams(tools, out)} == {"video", "audio"}


def test_cancel_removes_partial_file(tools, caps, long_clip, tmp_path):
    m = probe_media(long_clip, tools)
    p = Project.for_media(long_clip, m.duration_s)
    p.aspect, p.fit = "9:16", "blur_bg"
    plan = compiler.compile_export(p, m, "x-1080p", tmp_path / "cancel.mp4", caps=caps)
    seen = threading.Event()
    runner = fr.ExportRunner(tools, plan.steps, plan.output, inputs=plan.inputs, cleanup=plan.cleanup,
                             on_progress=lambda pr: seen.set() if pr.fraction > 0 else None)
    err = []

    def go():
        try:
            runner.run()
        except Exception as exc:  # noqa: BLE001
            err.append(exc)
    t = threading.Thread(target=go)
    t.start()
    assert seen.wait(60), "export never reported progress"
    assert runner.temp is not None and runner.temp.exists()            # a partial file really was being written
    runner.cancel()
    t.join(30)
    assert err and isinstance(err[0], fr.ExportCancelled)
    assert list(tmp_path.iterdir()) == []                               # no partial, no output, no temp
    log = fr.export_log_path().read_text(encoding="utf-8")
    assert "CANCELLED" in log and "-protocol_whitelist file,crypto,data,pipe" in log


def test_no_watermark_frame_matches_source(tools, caps, clip, tmp_path):
    """Re-encode at source size with no reframe: a frame must match the source frame (no logo, no overlay)."""
    m = probe_media(clip, tools)
    p = Project.for_media(clip, m.duration_s)
    plan = compiler.compile_export(p, m, "x-1080p", tmp_path / "w.mp4", caps=caps)
    out = run_plan(tools, plan)

    def gray(path):
        r = fr.run(tools.ffmpeg, ["-v", "error", "-ss", "2.5", "-i", str(path), "-frames:v", "1", "-vf",
                                  "scale=64:36,format=gray", "-f", "rawvideo", "-"], text=False)
        assert r.returncode == 0
        return r.stdout
    a, b = gray(clip), gray(out)
    assert len(a) == len(b) == 64 * 36
    diff = sum(abs(x - y) for x, y in zip(a, b)) / len(a)
    assert diff < 12, f"mean pixel difference {diff:.1f} suggests something was drawn over the picture"


def test_export_never_overwrites_existing_on_failure(tools, caps, clip, tmp_path):
    keep = tmp_path / "keep.mp4"
    keep.write_bytes(b"precious")
    steps = [fr.Step(["-i", str(tmp_path / "missing.mp4"), "-c", "copy", fr.OUTPUT_TOKEN], 1.0)]
    with pytest.raises(fr.ExportFailed):
        fr.ExportRunner(tools, steps, keep).run()
    assert keep.read_bytes() == b"precious"
    assert [f.name for f in tmp_path.iterdir()] == ["keep.mp4"]
