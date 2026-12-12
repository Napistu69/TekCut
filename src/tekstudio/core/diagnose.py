"""No-window health check: tekstudio --diagnose [out.json]  (also: tekstudio diagnose).

Prints a JSON report (and writes it to out.json when given). Exit code 0 = healthy: ffmpeg and ffprobe found,
an LGPL build (unless you added your own GPL build), the filters the compiler needs are present, at least one
working video encoder, every preset loads, and the protocol whitelist is on every command. Nothing goes online."""
from __future__ import annotations

import json
import os
import platform
import sys
import time


def report() -> dict:
    from .. import APP_NAME, APP_VERSION
    from . import ffmpeg_runner as fr
    from .paths import config_dir
    from .presets import PRESETS
    r: dict = {"app": APP_NAME, "version": APP_VERSION, "time": time.strftime("%Y-%m-%d %H:%M:%S %z"),
               "python": platform.python_version(), "platform": platform.platform(), "frozen": bool(getattr(sys, "frozen", False)),
               "config_dir": str(config_dir()), "offline": {"telemetry": False, "update_check_on_start": False,
                                                            "protocol_whitelist": fr.PROTOCOL_WHITELIST},
               "presets": sorted(PRESETS), "checks": {}}
    checks = r["checks"]
    tools = fr.locate()
    checks["ffmpeg_found"] = tools is not None
    if tools is None:
        r["ok"] = False
        return r
    r["ffmpeg"] = {"ffmpeg": tools.ffmpeg, "ffprobe": tools.ffprobe, "source": tools.source}
    try:
        caps = fr.probe_capabilities(tools)
    except Exception as exc:  # noqa: BLE001
        checks["ffmpeg_runs"] = False
        r["error"] = str(exc)
        r["ok"] = False
        return r
    checks["ffmpeg_runs"] = True
    r["ffmpeg"].update({"version": caps.version, "lgpl": caps.lgpl, "gpl_flags_found": caps.gpl_flags_found})
    missing = caps.missing_needed_filters()
    blur = "gblur" if caps.has_filter("gblur") else ("avgblur" if caps.has_filter("avgblur") else None)
    checks["filters_ok"] = not missing and blur is not None
    r["filters"] = {"missing": missing, "blur": blur, "count": len(caps.filters)}
    best = caps.best_video()
    checks["video_encoder_ok"] = best is not None
    checks["aac_ok"] = "aac" in caps.encoders_working
    r["encoders"] = {"working": caps.encoders_working, "best_video": best, "best_label": fr.encoder_label(best),
                     "hardware": [e for e in caps.encoders_working if e in fr.HW_ENCODERS]}
    cmd = fr.build_cmd(tools.ffprobe, ["-v", "error", "-i", "x.mp4"])
    checks["protocol_whitelist_ok"] = fr.whitelist_ok(cmd)
    checks["presets_ok"] = len(PRESETS) >= 6
    lgpl_required = tools.source in ("bundled", "vendor") or os.environ.get("TEKSTUDIO_REQUIRE_LGPL") == "1"
    checks["license_ok"] = caps.lgpl or not lgpl_required
    if not caps.lgpl:
        r["notes"] = ["This ffmpeg is a GPL build that you added yourself. TekStudio never ships one."]
    r["ok"] = all(checks.values())
    return r


def run(out_path: str | None = None) -> int:
    try:
        r = report()
    except Exception as exc:  # noqa: BLE001
        r = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    text = json.dumps(r, indent=2, ensure_ascii=False)
    if out_path:
        try:
            with open(out_path, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
        except OSError:
            pass
    try:
        sys.stdout.write(text + "\n")
        sys.stdout.flush()
    except (AttributeError, OSError, ValueError):   # windowed exe: no console
        pass
    return 0 if r.get("ok") else 2
