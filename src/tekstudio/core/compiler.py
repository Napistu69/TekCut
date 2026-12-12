"""Turns a project into ffmpeg commands.

Two roads:
  * Lossless (stream copy): nothing is re-encoded, so an export takes seconds and loses no quality. Possible when
    the preset is "lossless-copy", the shape stays "Source", and joined clips share the same codec settings.
    One segment = one ffmpeg run. Several segments = one quick copy per segment into a hidden work folder, then
    the concat demuxer joins them (also a copy).
  * Re-encode: each segment is its own fast-seeking input (-ss/-t), trimmed exactly, reframed, joined with the
    concat filter and encoded with the best encoder that passed the start-up test (GPU first).

The filter graph only ever uses filters that exist in an LGPL FFmpeg. The GPL-only ones (eq, boxblur, cropdetect,
hqdn3d, delogo, rubberband, vidstabdetect, vidstabtransform) are refused outright, and when the start-up probe
is known, any filter missing from this ffmpeg is refused too.
"""
from __future__ import annotations

import os
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import presets as P
from .ffmpeg_runner import OUTPUT_TOKEN, Capabilities, Step
from .media import MediaInfo, fmt_time, on_keyframe, prev_keyframe
from .project import Project

FORBIDDEN_FILTERS = frozenset({"eq", "boxblur", "cropdetect", "hqdn3d", "delogo", "rubberband", "vidstabdetect",
                               "vidstabtransform"})
ASPECT_RATIOS = {"16:9": (16, 9), "9:16": (9, 16), "1:1": (1, 1), "4:5": (4, 5)}
FIT_LABELS = {"fill": "Fill (crop)", "blur_bg": "Blurred background", "bars": "Fit with bars"}
AUDIO_RATE = 48000
INLINE_GRAPH_LIMIT = 6000


class CompileError(ValueError):
    pass


class ForbiddenFilterError(CompileError):
    pass


def _even(x: float) -> int:
    return max(2, int(round(x / 2.0)) * 2)


def canvas_size(aspect: str, long_edge: int | None, src_w: int, src_h: int) -> tuple[int, int]:
    """Output picture size for an aspect choice. long_edge None = derive from the source's short side."""
    src_w, src_h = max(2, src_w), max(2, src_h)
    if aspect == "source":
        if not long_edge:
            return _even(src_w), _even(src_h)
        short_edge = long_edge * 9 / 16
        box = (long_edge, short_edge) if src_w >= src_h else (short_edge, long_edge)
        k = min(1.0, box[0] / src_w, box[1] / src_h)
        return _even(src_w * k), _even(src_h * k)
    if aspect not in ASPECT_RATIOS:
        raise CompileError(f"Unknown aspect ratio {aspect!r}")
    short = (long_edge * 9 / 16) if long_edge else min(src_w, src_h)
    long_ = long_edge if long_edge else short * 16 / 9
    return {"16:9": (_even(long_), _even(short)), "9:16": (_even(short), _even(long_)),
            "1:1": (_even(short), _even(short)), "4:5": (_even(short), _even(short * 5 / 4))}[aspect]


_NAME = re.compile(r"(?:^|[,;])\s*(?:\[[^\]]*\]\s*)*([A-Za-z_][A-Za-z0-9_]*)")


def filter_names(graph: str) -> list[str]:
    """Filter names used in a filtergraph string (labels and arguments are skipped)."""
    names = []
    for chain in graph.split(";"):
        for part in chain.split(","):
            part = re.sub(r"\[[^\]]*\]", "", part).strip()
            if part:
                names.append(re.split(r"[=@]", part, maxsplit=1)[0].strip())
    return names


def assert_lgpl_safe(graph: str) -> None:
    bad = sorted(set(filter_names(graph)) & FORBIDDEN_FILTERS)
    if bad:
        raise ForbiddenFilterError(f"GPL-only filter(s) {', '.join(bad)} must never be used (TekStudio ships an "
                                   "LGPL FFmpeg that does not have them)")


class Graph:
    """Collects chains and checks every filter as it is added."""

    def __init__(self, available: set | None = None):
        self.available = set(available) if available else None
        self.chains: list[str] = []
        self.used: list[str] = []

    def f(self, name: str, args: str = "") -> str:
        if name in FORBIDDEN_FILTERS:
            raise ForbiddenFilterError(f"GPL-only filter {name!r} must never be used")
        if self.available is not None and name not in self.available:
            raise CompileError(f"This ffmpeg has no {name!r} filter, so TekStudio will not build a graph with it")
        self.used.append(name)
        return f"{name}={args}" if args else name

    def has(self, name: str) -> bool:
        return self.available is None or name in self.available

    def chain(self, ins: list[str], filters: list[str], outs: list[str]) -> None:
        self.chains.append("".join(f"[{i}]" for i in ins) + ",".join(filters) + "".join(f"[{o}]" for o in outs))

    def text(self) -> str:
        g = ";".join(self.chains)
        assert_lgpl_safe(g)
        return g


@dataclass
class ExportPlan:
    steps: list
    output: str
    lossless: bool
    reasons: list
    encoder: str | None = None
    canvas: tuple | None = None
    graph: str = ""
    inputs: list = field(default_factory=list)
    cleanup: list = field(default_factory=list)       # temp work folders to delete afterwards
    duration_s: float = 0.0


def _media_for(project: Project, media) -> dict[str, MediaInfo]:
    if isinstance(media, MediaInfo):
        if len(project.sources) != 1:
            raise CompileError("Pass one MediaInfo per source for multi-file projects")
        return {project.sources[0].id: media}
    return dict(media)


def _describe_mismatch(a: MediaInfo, b: MediaInfo) -> str:
    names = ("video codec", "video profile", "width", "height", "pixel format", "frame rate", "audio codec",
             "audio sample rate", "audio channels")
    diffs = [n for n, x, y in zip(names, a.stream_signature(), b.stream_signature()) if x != y]
    return ", ".join(diffs[:3])


def analyze_lossless(project: Project, media_info, preset, keyframes: dict | list | None = None) -> tuple[bool, list[str]]:
    """(is_lossless, reasons) in plain English. When lossless, reasons holds helpful notes (e.g. a cut that is not
    on a keyframe); when not, it says why the export has to re-encode."""
    preset = P.get(preset) if isinstance(preset, str) else preset
    media = _media_for(project, media_info)
    segs = project.enabled_segments
    if not segs:
        return False, ["There is nothing to export: every segment is switched off or empty."]
    reasons: list[str] = []
    if not preset.is_copy:
        reasons.append(f"The “{preset.short}” preset re-encodes so the file meets that platform's size and format "
                       "rules. Pick “Lossless copy” to keep the original quality.")
    if project.aspect != "source":
        reasons.append(f"Changing the shape to {project.aspect} redraws every frame, so the video is re-encoded.")
    used = [media[s.source] for s in segs if s.source in media]
    if len(used) != len(segs):
        raise CompileError("A segment's source file has not been read yet")
    first = used[0]
    for other in used[1:]:
        if other.stream_signature() != first.stream_signature():
            reasons.append(f"The clips differ ({_describe_mismatch(first, other)}), so they cannot be joined "
                           "without re-encoding.")
            break
    if not first.has_video:
        reasons.append("This file has no picture. Use the “Audio only” preset.")
    if reasons:
        return False, reasons
    notes = []
    kf_map = keyframes if isinstance(keyframes, dict) else ({project.sources[0].id: keyframes} if keyframes else {})
    for n, s in enumerate(segs, 1):
        kfs = kf_map.get(s.source)
        if not kfs:
            continue
        fps = media[s.source].fps or 30.0
        if s.start_s > 1e-3 and not on_keyframe(kfs, s.start_s, tol=0.5 / fps):
            k = prev_keyframe(kfs, s.start_s)
            notes.append(f"Segment {n} starts between keyframes ({fmt_time(s.start_s)}). A lossless copy begins at "
                         f"the keyframe before it ({fmt_time(k)}), up to {s.start_s - k:.2f} s early. Turn on "
                         "Snap to keyframe for exact cuts.")
    if first.vfr_hint:
        notes.append("This looks like variable-frame-rate (phone) video. Lossless copy keeps it as it is.")
    return True, notes


def _ext_for_copy(media: MediaInfo, output: str) -> str:
    ext = Path(output).suffix
    return ext or Path(media.path).suffix or ".mp4"


def _concat_list_line(name: str) -> str:
    return "file '" + name.replace("'", "'\\''") + "'"


def compile_export(project: Project, media_info, preset, output: str | os.PathLike, caps: Capabilities | None = None,
                   encoder: str | None = None, keyframes=None) -> ExportPlan:
    project.validate()
    preset = P.get(preset) if isinstance(preset, str) else preset
    media = _media_for(project, media_info)
    output = os.fspath(output)
    ok, reasons = analyze_lossless(project, media, preset, keyframes)
    segs = project.enabled_segments
    if not segs:
        raise CompileError(reasons[0] if reasons else "Nothing to export")
    src_paths = {s.id: s.path for s in project.sources}
    for s in segs:
        if os.path.normcase(os.path.abspath(src_paths[s.source])) == os.path.normcase(os.path.abspath(output)):
            raise CompileError("The export would replace your source file. Pick another name.")
    if preset.kind == "audio":
        return _compile_audio(project, media, preset, output, caps, src_paths)
    if ok:
        return _compile_copy(project, media, preset, output, src_paths, reasons)
    return _compile_reencode(project, media, preset.reencode_spec(), output, caps, encoder, src_paths, reasons)


def _compile_copy(project, media, preset, output, src_paths, notes) -> ExportPlan:
    segs = project.enabled_segments
    first = media[segs[0].source]
    ext = _ext_for_copy(first, output)
    mp4 = ext.lower() in (".mp4", ".m4v", ".mov", ".m4a")
    tail_args = (["-movflags", "+faststart"] if mp4 else [])
    # MP4/MOV: leave timestamps to the muxer (edit lists). make_zero there turns the audio pre-roll before the
    # keyframe and the B-frame delay into real playing time, so cuts came out ~0.1 s long on x264 sources.
    shift = [] if mp4 else ["-avoid_negative_ts", "make_zero"]
    common = ["-map", "0:V?", "-map", "0:a?", "-c", "copy", *shift]
    total = sum(s.duration for s in segs)
    inputs = sorted({src_paths[s.source] for s in segs})
    if len(segs) == 1:
        s = segs[0]
        args = ["-ss", f"{s.start_s:.6f}", "-i", src_paths[s.source], "-t", f"{s.duration:.6f}", *common,
                "-map_metadata", "0", *tail_args, OUTPUT_TOKEN]
        return ExportPlan([Step(args, s.duration, "Copying (lossless)")], output, True, notes, inputs=inputs,
                          duration_s=total)
    out_dir = Path(output).resolve().parent
    work = out_dir / f".tekstudio-work-{uuid.uuid4().hex[:8]}"
    steps = []
    names = []
    for n, s in enumerate(segs):
        name = f"seg_{n:03d}{ext}"
        names.append(name)
        steps.append(Step(["-ss", f"{s.start_s:.6f}", "-i", src_paths[s.source], "-t", f"{s.duration:.6f}", *common,
                           str(work / name)], s.duration, f"Copying segment {n + 1} of {len(segs)}"))
    listing = work / "list.txt"
    steps.insert(0, _MkWork(work, listing, "\n".join(_concat_list_line(nm) for nm in names) + "\n"))
    steps.append(Step(["-f", "concat", "-i", str(listing), "-map", "0", "-c", "copy", *tail_args, OUTPUT_TOKEN],
                      total * 0.2, "Joining segments (lossless)"))
    return ExportPlan(steps, output, True, notes, inputs=inputs, cleanup=[work], duration_s=total)


class _MkWork(Step):
    """A non-ffmpeg step: creates the work folder and the concat list. The runner calls prepare()."""

    def __init__(self, work: Path, listing: Path, text: str):
        super().__init__(args=[], duration_s=0.0, label="Preparing")
        self.work, self.listing, self.text = work, listing, text

    def prepare(self) -> None:
        self.work.mkdir(parents=True, exist_ok=True)
        self.listing.write_text(self.text, encoding="utf-8")


def _reframe(g: Graph, k: int, src_label: str, out_label: str, fit: str, W: int, H: int, anchor: float,
             bar_color: str, same_shape: bool) -> None:
    a = f"{min(1.0, max(0.0, anchor)):.4f}"
    if same_shape:
        g.chain([src_label], [g.f("scale", f"{W}:{H}"), g.f("setsar", "1")], [out_label])
        return
    if fit == "fill":
        g.chain([src_label], [g.f("scale", f"{W}:{H}:force_original_aspect_ratio=increase"),
                              g.f("crop", f"{W}:{H}:(iw-ow)*{a}:(ih-oh)*{a}"), g.f("setsar", "1")], [out_label])
    elif fit == "bars":
        col = "0x" + bar_color.lstrip("#").upper()
        g.chain([src_label], [g.f("scale", f"{W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2"),
                              g.f("setsar", "1"), g.f("pad", f"{W}:{H}:(ow-iw)/2:(oh-ih)/2:color={col}")], [out_label])
    elif fit == "blur_bg":
        blur = (g.f("gblur", "sigma=12") if g.has("gblur") else
                g.f("avgblur", "sizeX=12") if g.has("avgblur") else None)
        if blur is None:
            raise CompileError("This ffmpeg has neither gblur nor avgblur, so a blurred background is not possible")
        sw, sh = _even(W / 4), _even(H / 4)
        g.chain([src_label], [g.f("split", "2")], [f"bg{k}", f"fg{k}"])
        g.chain([f"bg{k}"], [g.f("scale", f"{W}:{H}:force_original_aspect_ratio=increase"), g.f("crop", f"{W}:{H}"),
                             g.f("scale", f"{sw}:{sh}"), blur, g.f("scale", f"{W}:{H}"), g.f("setsar", "1")],
                [f"bb{k}"])
        g.chain([f"fg{k}"], [g.f("scale", f"{W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2"),
                             g.f("setsar", "1")], [f"ff{k}"])
        g.chain([f"bb{k}", f"ff{k}"], [g.f("overlay", "(main_w-overlay_w)/2:(main_h-overlay_h)/2")], [out_label])
    else:
        raise CompileError(f"Unknown fit mode {fit!r}")


def _graph_args(graph: str, work_parent: Path) -> tuple[list[str], list[Path]]:
    if len(graph) <= INLINE_GRAPH_LIMIT:
        return ["-filter_complex", graph], []
    script = work_parent / f".tekstudio-graph-{uuid.uuid4().hex[:8]}.txt"
    script.write_text(graph, encoding="utf-8")
    return ["-/filter_complex", str(script)], [script]


def _compile_reencode(project, media, preset, output, caps, encoder, src_paths, reasons) -> ExportPlan:
    segs = project.enabled_segments
    first = media[segs[0].source]
    if not first.has_video:
        raise CompileError("This file has no picture. Use the “Audio only” preset.")
    enc = encoder or (caps.best_video() if caps else None)
    if not enc:
        raise CompileError("No working video encoder was found in this ffmpeg. Run Settings > FFmpeg > Test again.")
    g = Graph(set(caps.filters) if caps and caps.filters else None)
    aspect = preset.forced_aspect or project.aspect
    sw, sh = first.display_size
    W, H = canvas_size(aspect, (preset.canvas or {}).get("long_edge"), sw, sh)
    args: list[str] = []
    if enc == "h264_vaapi":
        args += ["-vaapi_device", "/dev/dri/renderD128"]
    for s in segs:
        args += ["-ss", f"{s.start_s:.6f}", "-t", f"{s.duration:.6f}", "-i", src_paths[s.source]]
    pairs = []
    for k, s in enumerate(segs):
        m = media[s.source]
        g.chain([f"{k}:v:0"], [g.f("trim", f"duration={s.duration:.6f}"), g.f("setpts", "PTS-STARTPTS")], [f"vt{k}"])
        mw, mh = m.display_size
        same = (aspect == "source") or abs(mw / max(mh, 1) - W / H) < 0.005
        _reframe(g, k, f"vt{k}", f"v{k}", project.fit, W, H, project.crop_anchor, project.bar_color, same)
        if m.has_audio:
            g.chain([f"{k}:a:0"], [g.f("atrim", f"duration={s.duration:.6f}"), g.f("asetpts", "PTS-STARTPTS"),
                                   g.f("aformat", f"sample_rates={AUDIO_RATE}:channel_layouts=stereo")], [f"a{k}"])
        else:
            g.chain([], [g.f("anullsrc", f"channel_layout=stereo:sample_rate={AUDIO_RATE}"),
                         g.f("atrim", f"duration={s.duration:.6f}")], [f"a{k}"])
        pairs += [f"v{k}", f"a{k}"]
    if len(segs) > 1:
        g.chain(pairs, [g.f("concat", f"n={len(segs)}:v=1:a=1")], ["vc", "ac"])
        vlab, alab = "vc", "ac"
    else:
        vlab, alab = "v0", "a0"
    post = []
    src_fps = first.fps or 0
    fps_max = preset.fps_max or 0
    if fps_max and src_fps > fps_max + 0.01:
        post.append(g.f("fps", f"{fps_max:g}"))
    elif first.vfr_hint and src_fps:
        post.append(g.f("fps", f"{min(round(src_fps, 3), fps_max or 1000):g}"))
    if enc == "h264_vaapi":
        post += [g.f("format", "nv12"), g.f("hwupload")]
    elif enc in ("h264_qsv", "hevc_qsv"):
        post.append(g.f("format", "nv12"))
    else:
        post.append(g.f("format", "yuv420p"))
    g.chain([vlab], post, ["vout"])
    graph = g.text()
    out_dir = Path(output).resolve().parent
    gargs, extra_clean = _graph_args(graph, out_dir)
    args += gargs
    args += ["-map", "[vout]", "-map", f"[{alab}]"]
    args += P.video_encoder_args(enc, preset.video)
    args += P.audio_encoder_args(preset.audio)
    args += ["-map_metadata", "-1", *P.container_args(preset.container), OUTPUT_TOKEN]
    total = sum(s.duration for s in segs)
    return ExportPlan([Step(args, total, "Re-encoding")], output, False, reasons, encoder=enc, canvas=(W, H),
                      graph=graph, inputs=sorted(set(src_paths[s.source] for s in segs)), cleanup=extra_clean,
                      duration_s=total)


def _compile_audio(project, media, preset, output, caps, src_paths) -> ExportPlan:
    segs = project.enabled_segments
    for s in segs:
        if not media[s.source].has_audio:
            raise CompileError("This video has no sound to export.")
    g = Graph(set(caps.filters) if caps and caps.filters else None)
    args: list[str] = []
    for s in segs:
        args += ["-ss", f"{s.start_s:.6f}", "-t", f"{s.duration:.6f}", "-i", src_paths[s.source]]
    labels = []
    for k, s in enumerate(segs):
        g.chain([f"{k}:a:0"], [g.f("atrim", f"duration={s.duration:.6f}"), g.f("asetpts", "PTS-STARTPTS"),
                               g.f("aformat", f"sample_rates={int(preset.audio.get('sample_rate') or AUDIO_RATE)}"
                                              ":channel_layouts=stereo")], [f"a{k}"])
        labels.append(f"a{k}")
    if len(segs) > 1:
        g.chain(labels, [g.f("concat", f"n={len(segs)}:v=0:a=1")], ["aout"])
        alab = "aout"
    else:
        alab = "a0"
    graph = g.text()
    gargs, extra_clean = _graph_args(graph, Path(output).resolve().parent)
    args += gargs + ["-map", f"[{alab}]", "-vn", *P.audio_encoder_args(preset.audio), "-map_metadata", "-1",
                     *P.container_args(preset.container), OUTPUT_TOKEN]
    total = sum(s.duration for s in segs)
    reasons = ["Audio only: the sound is re-encoded to AAC."]
    return ExportPlan([Step(args, total, "Exporting audio")], output, False, reasons, encoder=None, graph=graph,
                      inputs=sorted(set(src_paths[s.source] for s in segs)), cleanup=extra_clean, duration_s=total)


def default_output_name(source_path: str, preset, aspect: str = "source") -> str:
    preset = P.get(preset) if isinstance(preset, str) else preset
    src = Path(source_path)
    ext = src.suffix if preset.is_copy and aspect == "source" else (preset.reencode_spec().extension or ".mp4")
    tag = "cut" if preset.is_copy else preset.id
    return str(src.with_name(f"{src.stem}-{tag}{ext}"))
