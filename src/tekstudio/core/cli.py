"""tekstudio: the command-line face of TekStudio (no window, works the same on Windows, macOS and Linux).

    tekstudio probe <file>                       what is inside a file (JSON)
    tekstudio keyframes <file>                   keyframe times in seconds (JSON list)
    tekstudio cut <file> --start S --end E -o OUT [--preset ID] [--aspect 9:16] [--fit blur_bg] [--anchor 0.4]
    tekstudio export <project.tekstudio> -o OUT [--preset ID]
    tekstudio presets                            list export presets
    tekstudio diagnose                           health report (JSON)
"""
from __future__ import annotations

import argparse
import json
import sys

from .. import APP_NAME, APP_VERSION


def _tools():
    from . import ffmpeg_runner as fr
    return fr.require()


def _print(obj) -> None:
    sys.stdout.write(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def _progress_printer(quiet: bool):
    last = [-1]

    def cb(p):
        if quiet:
            return
        pct = int(p.fraction * 100)
        if pct != last[0]:
            last[0] = pct
            eta = f"  ETA {p.eta_s:.0f}s" if p.eta_s is not None else ""
            sys.stderr.write(f"\r  {pct:3d}%  step {p.step}/{p.steps}{eta}   ")
            sys.stderr.flush()
    return cb


def _run_plan(plan, tools, quiet: bool) -> int:
    from .ffmpeg_runner import ExportFailed, ExportRunner
    if not quiet:
        badge = "LOSSLESS stream copy" if plan.lossless else f"Re-encode ({plan.encoder or 'audio'})"
        sys.stderr.write(f"{badge}\n")
        for r in plan.reasons:
            sys.stderr.write(f"  - {r}\n")
    runner = ExportRunner(tools, plan.steps, plan.output, on_progress=_progress_printer(quiet), inputs=plan.inputs,
                          cleanup=plan.cleanup)
    try:
        out = runner.run()
    except ExportFailed as exc:
        sys.stderr.write(f"\nExport failed: {exc}\n")
        return 1
    except KeyboardInterrupt:
        runner.cancel()
        sys.stderr.write("\nCancelled.\n")
        return 130
    if not quiet:
        sys.stderr.write("\n")
    _print({"output": str(out), "lossless": plan.lossless, "encoder": plan.encoder, "canvas": plan.canvas,
            "reasons": plan.reasons})
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tekstudio", description=f"{APP_NAME} {APP_VERSION}: offline Quick Cut video "
                                 "tool (lossless trim, split, merge, reframe, export).")
    ap.add_argument("--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe", help="show what is inside a media file")
    p.add_argument("file")
    p = sub.add_parser("keyframes", help="list keyframe times (seconds)")
    p.add_argument("file")
    for name in ("cut", "export"):
        p = sub.add_parser(name, help="cut one range from a file" if name == "cut" else "export a .tekstudio project")
        p.add_argument("file")
        if name == "cut":
            p.add_argument("--start", type=float, required=True)
            p.add_argument("--end", type=float, required=True)
        p.add_argument("-o", "--output", required=True)
        p.add_argument("--preset", default=None, help="lossless-copy (default for cut), x-1080p, "
                       "shorts-reels-1080x1920, square-1080, small-share, audio-only")
        p.add_argument("--aspect", default=None, choices=["source", "16:9", "9:16", "1:1", "4:5"])
        p.add_argument("--fit", default=None, choices=["fill", "blur_bg", "bars"])
        p.add_argument("--anchor", type=float, default=None)
        p.add_argument("--bar-color", default=None)
        p.add_argument("--encoder", default=None, help="force one encoder (must have passed the start-up test)")
        p.add_argument("-q", "--quiet", action="store_true")
    sub.add_parser("presets", help="list export presets")
    sub.add_parser("diagnose", help="health report (JSON)")
    a = ap.parse_args(argv)

    if a.cmd == "diagnose":
        from .diagnose import run
        return run(None)
    if a.cmd == "presets":
        from .presets import PRESETS
        _print([{"id": p.id, "label": p.label, "kind": p.kind, "description": p.description} for p in PRESETS.values()])
        return 0

    from .ffmpeg_runner import FFmpegMissing
    from .media import ProbeError, probe_keyframes, probe_media
    try:
        tools = _tools()
        if a.cmd == "probe":
            _print(probe_media(a.file, tools).to_dict())
            return 0
        if a.cmd == "keyframes":
            _print(probe_keyframes(a.file, tools))
            return 0
        from . import compiler
        from .ffmpeg_runner import probe_capabilities
        from .project import Project, ProjectError
        if a.cmd == "cut":
            info = probe_media(a.file, tools)
            end = min(a.end, info.duration_s) if info.duration_s else a.end
            if end <= a.start:
                sys.stderr.write("--end must be after --start (and inside the file)\n")
                return 2
            proj = Project.for_media(a.file, info.duration_s)
            seg = proj.segments[0]
            seg.start_s, seg.end_s = max(0.0, a.start), end
            proj.preset = a.preset or "lossless-copy"
            media = {proj.sources[0].id: info}
        else:
            try:
                proj = Project.load(a.file)
            except ProjectError as exc:
                sys.stderr.write(f"{exc}\n")
                return 2
            if a.preset:
                proj.preset = a.preset
            media = {s.id: probe_media(s.path, tools) for s in proj.sources}
        if a.aspect:
            proj.aspect = a.aspect
        if a.fit:
            proj.fit = a.fit
        if a.anchor is not None:
            proj.crop_anchor = a.anchor
        if a.bar_color:
            proj.bar_color = a.bar_color
        caps = probe_capabilities(tools)
        plan = compiler.compile_export(proj, media, proj.preset, a.output, caps=caps, encoder=a.encoder)
        return _run_plan(plan, tools, a.quiet)
    except FFmpegMissing as exc:
        sys.stderr.write(f"{exc}\n")
        return 3
    except (ProbeError, ValueError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
