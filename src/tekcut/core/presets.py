"""Export presets. The values live in presets/*.json (data, not code), so they can change without new code.

Every MP4 preset gets -movflags +faststart (plays while still downloading) and every H.264 preset gets
-pix_fmt yuv420p (plays everywhere). Platform limits change: recheck X/YouTube/Instagram guidance before a release.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

PRESET_DIR = Path(__file__).with_name("presets")
KINDS = ("copy", "video", "audio")


class PresetError(ValueError):
    pass


@dataclass(frozen=True)
class Preset:
    id: str
    label: str
    short: str
    description: str
    kind: str                       # copy | video | audio
    container: str                  # ffmpeg muxer name, or "source"
    extension: str = ""
    canvas: dict = field(default_factory=dict)
    fps_max: float = 0
    video: dict = field(default_factory=dict)
    audio: dict = field(default_factory=dict)
    fallback: dict = field(default_factory=dict)
    order: int = 99

    @property
    def is_copy(self) -> bool:
        return self.kind == "copy"

    @property
    def forced_aspect(self) -> str | None:
        return (self.canvas or {}).get("aspect")

    def reencode_spec(self) -> "Preset":
        """The settings used when this preset has to re-encode (a copy preset uses its fallback block)."""
        if not self.is_copy:
            return self
        fb = self.fallback or {}
        return Preset(id=self.id, label=self.label, short=self.short, description=self.description, kind="video",
                      container=fb.get("container", "mp4"), extension=fb.get("extension", ".mp4"),
                      canvas=fb.get("canvas", {}), fps_max=fb.get("fps_max", 0), video=fb.get("video", {}),
                      audio=fb.get("audio", {}), order=self.order)


def _from_dict(d: dict) -> Preset:
    for key in ("id", "label", "description", "kind", "container"):
        if key not in d:
            raise PresetError(f"Preset is missing {key!r}: {d.get('id', '?')}")
    if d["kind"] not in KINDS:
        raise PresetError(f"Preset {d['id']} has unknown kind {d['kind']!r}")
    if d["kind"] == "video" and d.get("video", {}).get("codec") != "h264":
        raise PresetError(f"Preset {d['id']}: v0.1 video presets are H.264")
    return Preset(id=d["id"], label=d["label"], short=d.get("short", d["label"]), description=d["description"],
                  kind=d["kind"], container=d["container"], extension=d.get("extension", ""),
                  canvas=d.get("canvas", {}), fps_max=float(d.get("fps_max", 0) or 0), video=d.get("video", {}),
                  audio=d.get("audio", {}), fallback=d.get("fallback", {}), order=int(d.get("order", 99)))


def load_presets(folder: Path = PRESET_DIR) -> dict[str, Preset]:
    out = {}
    for f in sorted(Path(folder).glob("*.json")):
        p = _from_dict(json.loads(f.read_text(encoding="utf-8")))
        if p.id != f.stem:
            raise PresetError(f"{f.name}: id {p.id!r} must match the file name")
        out[p.id] = p
    return dict(sorted(out.items(), key=lambda kv: kv[1].order))


PRESETS: dict[str, Preset] = load_presets()
PRESET_IDS = tuple(PRESETS)


def get(pid: str) -> Preset:
    try:
        return PRESETS[pid]
    except KeyError as exc:
        raise PresetError(f"Unknown preset {pid!r}. Choose one of: {', '.join(PRESET_IDS)}") from exc


# -- quality mapping: one "quality" word in the JSON, translated per encoder here ------------------------------
CQ = {"high": 23, "small": 28}           # NVENC constant-quality level
CRF = {"high": 20, "small": 26}          # x264 (only with your own GPL ffmpeg)


def video_encoder_args(enc: str, v: dict) -> list[str]:
    """Rate control for one encoder. HW mappings follow vendor docs; verify on real GPUs before each release."""
    q = v.get("quality", "high")
    tgt, mx = int(v.get("target_kbps", 6000)), int(v.get("max_kbps", 9000))
    rate = ["-b:v", f"{tgt}k", "-maxrate", f"{mx}k", "-bufsize", f"{mx * 2}k"]
    if enc in ("h264_nvenc", "hevc_nvenc"):
        return ["-c:v", enc, "-preset", "p5", "-rc", "vbr", "-cq", str(CQ.get(q, 23)), "-b:v", f"{tgt}k",
                "-maxrate", f"{mx}k", "-bufsize", f"{mx * 2}k", "-pix_fmt", "yuv420p"]
    if enc in ("h264_qsv", "hevc_qsv"):
        return ["-c:v", enc, "-preset", "medium", *rate, "-pix_fmt", "nv12"]       # nv12 = 8-bit 4:2:0 for QSV
    if enc in ("h264_amf", "hevc_amf"):
        return ["-c:v", enc, "-quality", "balanced", "-rc", "vbr_peak", *rate, "-pix_fmt", "yuv420p"]
    if enc == "h264_videotoolbox":
        return ["-c:v", enc, *rate, "-pix_fmt", "yuv420p"]
    if enc == "h264_vaapi":
        return ["-c:v", enc, *rate]
    if enc == "libx264":
        return ["-c:v", enc, "-preset", "medium", "-crf", str(CRF.get(q, 20)), "-maxrate", f"{mx}k",
                "-bufsize", f"{mx * 2}k", "-pix_fmt", "yuv420p", "-profile:v", "high"]
    if enc == "libopenh264":
        return ["-c:v", enc, "-b:v", f"{tgt}k", "-maxrate", f"{mx}k", "-pix_fmt", "yuv420p", "-profile:v", "high"]
    if enc == "mpeg4":
        return ["-c:v", "mpeg4", "-q:v", "3" if q == "high" else "6", "-pix_fmt", "yuv420p"]
    raise PresetError(f"No settings for encoder {enc!r}")


def audio_encoder_args(a: dict) -> list[str]:
    codec = a.get("codec", "aac")
    args = ["-c:a", codec, "-b:a", str(a.get("bitrate", "160k"))]
    if a.get("sample_rate"):
        args += ["-ar", str(int(a["sample_rate"]))]
    if a.get("channels"):
        args += ["-ac", str(int(a["channels"]))]
    return args


def container_args(container: str) -> list[str]:
    if container in ("mp4", "mov", "ipod"):
        return ["-movflags", "+faststart"]
    return []
