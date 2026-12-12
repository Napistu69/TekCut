"""Unit tests: no ffmpeg needed."""
from __future__ import annotations

import json

import pytest

from tekstudio.core import compiler, presets
from tekstudio.core import ffmpeg_runner as fr
from tekstudio.core.media import AudioStream, MediaInfo, nearest_keyframe, parse_keyframes, parse_probe, prev_keyframe
from tekstudio.core.project import Project, ProjectError, UndoStack


def info(path="/v/a.mp4", w=1920, h=1080, dur=10.0, audio=True, **kw):
    m = MediaInfo(path=path, duration_s=dur, container="mov,mp4,m4a,3gp,3g2,mj2", has_video=True, width=w, height=h,
                  fps=30.0, fps_str="30/1", avg_fps_str="30/1", vcodec="h264", vprofile="High", pix_fmt="yuv420p",
                  video_streams=1, audio=[AudioStream(1, "aac", 48000, 2)] if audio else [])
    for k, v in kw.items():
        setattr(m, k, v)
    return m


def project(path="/v/a.mp4", dur=10.0, **kw):
    p = Project.for_media(path, dur)
    for k, v in kw.items():
        setattr(p, k, v)
    return p


# ---------------------------------------------------------------- probe / keyframes parsing
def test_parse_probe_reads_streams_rotation_and_vfr():
    data = {"format": {"format_name": "mov,mp4", "duration": "12.5", "size": "100"},
            "streams": [{"index": 0, "codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080,
                         "r_frame_rate": "30/1", "avg_frame_rate": "29219/1000", "pix_fmt": "yuv420p",
                         "side_data_list": [{"rotation": -90}]},
                        {"index": 1, "codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2},
                        {"index": 2, "codec_type": "video", "codec_name": "mjpeg", "disposition": {"attached_pic": 1}}]}
    m = parse_probe("x.mp4", data)
    assert m.duration_s == 12.5 and m.vcodec == "h264" and m.has_audio and m.acodec == "aac"
    assert m.rotation == -90 and m.display_size == (1080, 1920)
    assert m.vfr_hint and m.video_streams == 1


def test_parse_keyframes_and_snapping():
    kfs = parse_keyframes("0.000000,0.0,K__\n0.033,0.033,___\n2.000000,2.0,K__\nN/A,4.0,K__\n")
    assert kfs == [0.0, 2.0, 4.0]
    assert nearest_keyframe(kfs, 2.9) == 2.0 and nearest_keyframe(kfs, 3.1) == 4.0
    assert prev_keyframe(kfs, 3.9) == 2.0


# ---------------------------------------------------------------- lossless eligibility
def test_lossless_when_copy_preset_and_source_shape():
    ok, reasons = compiler.analyze_lossless(project(), info(), "lossless-copy")
    assert ok and reasons == []


@pytest.mark.parametrize("pid", ["x-1080p", "shorts-reels-1080x1920", "square-1080", "small-share"])
def test_social_preset_explains_reencode(pid):
    ok, reasons = compiler.analyze_lossless(project(preset=pid), info(), pid)
    assert not ok and "re-encodes" in reasons[0]


def test_reframe_explains_reencode():
    ok, reasons = compiler.analyze_lossless(project(aspect="9:16"), info(), "lossless-copy")
    assert not ok and "9:16" in reasons[0] and "re-encoded" in reasons[0]


def test_off_keyframe_start_is_noted_in_plain_english():
    p = project()
    p.segments[0].start_s = 1.5
    ok, reasons = compiler.analyze_lossless(p, info(), "lossless-copy", keyframes=[0.0, 1.0, 2.0])
    assert ok and "between keyframes" in reasons[0] and "Snap to keyframe" in reasons[0]


def test_mismatched_sources_cannot_be_joined_losslessly():
    p = project()
    s2 = p.add_source("/v/b.mp4")
    p.segments.append(type(p.segments[0])("g2", s2.id, 0, 2))
    ok, reasons = compiler.analyze_lossless(p, {"s1": info(), s2.id: info("/v/b.mp4", w=1280, h=720)},
                                            "lossless-copy")
    assert not ok and "differ" in reasons[0] and "width" in reasons[0]


def test_nothing_enabled():
    p = project()
    p.segments[0].enabled = False
    ok, reasons = compiler.analyze_lossless(p, info(), "lossless-copy")
    assert not ok and "nothing to export" in reasons[0].lower()


# ---------------------------------------------------------------- compiler / GPL guard
@pytest.mark.parametrize("name", sorted(compiler.FORBIDDEN_FILTERS))
def test_forbidden_gpl_filters_are_blocked(name):
    with pytest.raises(compiler.ForbiddenFilterError):
        compiler.Graph().f(name)
    with pytest.raises(compiler.ForbiddenFilterError):
        compiler.assert_lgpl_safe(f"[0:v]scale=10:10,{name}=x[out]")


def test_forbidden_list_covers_the_brief():
    assert {"eq", "boxblur", "cropdetect", "hqdn3d", "delogo", "rubberband", "vidstabdetect",
            "vidstabtransform"} <= compiler.FORBIDDEN_FILTERS


def test_missing_filter_is_refused_when_probe_known():
    g = compiler.Graph(available={"scale"})
    with pytest.raises(compiler.CompileError):
        g.f("gblur")


@pytest.mark.parametrize("fit,must,never", [("fill", ["crop"], ["pad", "overlay"]),
                                            ("blur_bg", ["split", "gblur", "overlay"], ["boxblur"]),
                                            ("bars", ["pad"], ["overlay"])])
def test_fit_modes_build_lgpl_safe_graphs(fit, must, never):
    p = project(aspect="9:16", fit=fit, bar_color="#112233")
    plan = compiler.compile_export(p, info(), "x-1080p", "/out/x.mp4", encoder="libopenh264")
    names = compiler.filter_names(plan.graph)
    assert all(m in names for m in must) and not any(n in names for n in never)
    assert plan.canvas == (1080, 1920) and not plan.lossless
    args = plan.steps[0].args
    assert "+faststart" in args and args[args.index("-pix_fmt") + 1] == "yuv420p"
    if fit == "bars":
        assert "color=0x112233" in plan.graph
    if fit == "fill":
        assert "*0.4000" in plan.graph                 # talking-head anchor


def test_blur_falls_back_to_avgblur_never_boxblur():
    avail = set(fr.NEEDED_FILTERS) | {"avgblur", "split", "overlay", "crop", "pad"}
    caps = fr.Capabilities(filters=sorted(avail), encoders_working=["libopenh264"])
    p = project(aspect="9:16", fit="blur_bg")
    plan = compiler.compile_export(p, info(), "x-1080p", "/out/x.mp4", caps=caps)
    assert "avgblur" in compiler.filter_names(plan.graph) and "gblur" not in compiler.filter_names(plan.graph)


def test_canvas_sizes():
    assert compiler.canvas_size("16:9", 1920, 3840, 2160) == (1920, 1080)
    assert compiler.canvas_size("4:5", 1920, 1920, 1080) == (1080, 1350)
    assert compiler.canvas_size("1:1", 1280, 1920, 1080) == (720, 720)
    assert compiler.canvas_size("source", 1920, 3840, 2160) == (1920, 1080)
    assert compiler.canvas_size("source", 1920, 640, 360) == (640, 360)       # never upscales


def test_forced_aspect_preset_wins():
    plan = compiler.compile_export(project(), info(), "square-1080", "/o/a.mp4", encoder="libopenh264")
    assert plan.canvas == (1080, 1080)


def test_lossless_plans():
    p = project()
    plan = compiler.compile_export(p, info(), "lossless-copy", "/o/a.mp4")
    assert plan.lossless and len(plan.steps) == 1 and "copy" in plan.steps[0].args
    p.split_at(5.0)
    plan = compiler.compile_export(p, info(), "lossless-copy", "/o/a.mp4")
    assert plan.lossless and plan.cleanup and "concat" in plan.steps[-1].args


def test_export_may_not_replace_source():
    with pytest.raises(compiler.CompileError):
        compiler.compile_export(project("/v/a.mp4"), info("/v/a.mp4"), "lossless-copy", "/v/a.mp4")


def test_audio_only_needs_sound():
    with pytest.raises(compiler.CompileError):
        compiler.compile_export(project(), info(audio=False), "audio-only", "/o/a.m4a")


# ---------------------------------------------------------------- whitelist
def test_whitelist_before_every_input():
    cmd = fr.build_cmd("ffmpeg", ["-ss", "1", "-i", "a.mp4", "-i", "b.mp4", "out.mp4"])
    assert fr.whitelist_ok(cmd) and cmd.count("-protocol_whitelist") == 2
    assert not fr.whitelist_ok(["ffmpeg", "-i", "x"])
    with pytest.raises(ValueError):
        fr.build_cmd("ffprobe", ["x.mp4"])


def test_every_compiled_command_is_whitelisted():
    p = project(aspect="9:16", fit="blur_bg")
    p.split_at(4.0)
    for pid in presets.PRESET_IDS:
        plan = compiler.compile_export(p, info(), pid, "/o/out" + (".m4a" if pid == "audio-only" else ".mp4"),
                                       encoder="libopenh264")
        for st in plan.steps:
            if st.args:
                assert fr.whitelist_ok(fr.build_cmd("ffmpeg", st.args))


def test_parsers():
    assert {"gblur", "anullsrc"} <= fr.parse_filters(" TS gblur             V->V       Blur\n ... anullsrc  |->A  Null")
    assert fr.parse_encoders(" ------\n V....D libopenh264  OpenH264\n A....D aac  AAC\n") == {"libopenh264", "aac"}


# ---------------------------------------------------------------- presets
def test_six_presets_load_with_required_rules():
    assert list(presets.PRESETS) == ["lossless-copy", "x-1080p", "shorts-reels-1080x1920", "square-1080",
                                     "small-share", "audio-only"]
    for p in presets.PRESETS.values():
        assert p.description and p.label
        if p.kind == "video":
            assert p.video["codec"] == "h264" and p.container == "mp4"
    for enc in ("h264_nvenc", "h264_amf", "libopenh264", "libx264", "h264_videotoolbox"):
        a = presets.video_encoder_args(enc, {"quality": "high"})
        assert a[a.index("-pix_fmt") + 1] == "yuv420p"
    assert presets.container_args("mp4") == ["-movflags", "+faststart"]


# ---------------------------------------------------------------- project file + undo
def test_project_roundtrip_relative_paths_and_unknown_keys(tmp_path):
    media = tmp_path / "clips" / "take1.mp4"
    media.parent.mkdir()
    media.write_bytes(b"x")
    p = Project.for_media(str(media), 9.0)
    p.split_at(3.0)
    p.segments[1].enabled = False
    p.aspect, p.fit, p.crop_anchor, p.preset = "4:5", "bars", 0.25, "x-1080p"
    p.extra["future_feature"] = {"keep": [1, 2]}
    out = p.save(tmp_path / "proj")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert out.suffix == ".tekstudio" and data["format"] == "tekstudio-project" and data["version"] == 1
    assert data["sources"][0]["path"] == "clips/take1.mp4" and data["future_feature"] == {"keep": [1, 2]}
    q = Project.load(out)
    assert q.snapshot() == p.snapshot() and q.sources[0].path == str(media)
    assert not list(tmp_path.glob(".*tmp"))                     # atomic save left no temp file


def test_project_rejects_bad_files(tmp_path):
    f = tmp_path / "bad.tekstudio"
    f.write_text('{"format": "something-else", "version": 1}')
    with pytest.raises(ProjectError):
        Project.load(f)
    f.write_text('{"format": "tekstudio-project", "version": 99}')
    with pytest.raises(ProjectError, match="newer"):
        Project.load(f)
    with pytest.raises(ProjectError):
        project(aspect="3:2").validate()


def test_segment_editing():
    p = project(dur=10)
    left, right = p.split_at(4.0)
    assert (left.end_s, right.start_s) == (4.0, 4.0) and len(p.segments) == 2
    assert p.split_at(4.01) is None                              # too close to an edge
    p.set_in(right.id, 5.0)
    with pytest.raises(ProjectError):
        p.set_out(right.id, 4.0)
    assert p.move(right.id, -1) and p.segments[0].id == right.id
    p.toggle(left.id)
    assert p.total_duration == pytest.approx(5.0)


def test_undo_redo():
    p = project(dur=10)
    st = UndoStack()
    st.checkpoint(p.snapshot())
    p.split_at(5.0)
    st.checkpoint(p.snapshot())
    p.aspect = "9:16"
    p.restore(st.undo(p.snapshot()))
    assert p.aspect == "source" and len(p.segments) == 2
    p.restore(st.undo(p.snapshot()))
    assert len(p.segments) == 1 and not st.can_undo
    p.restore(st.redo(p.snapshot()))
    p.restore(st.redo(p.snapshot()))
    assert p.aspect == "9:16" and not st.can_redo
