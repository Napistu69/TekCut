"""Reading a media file: what is in it (probe_media) and where its keyframes are (probe_keyframes).

Both use ffprobe as a separate program, always with the protocol whitelist (see ffmpeg_runner.build_cmd)."""
from __future__ import annotations

import bisect
import json
import os
from dataclasses import asdict, dataclass, field
from fractions import Fraction

from . import ffmpeg_runner as fr


class ProbeError(RuntimeError):
    pass


@dataclass
class AudioStream:
    index: int
    codec: str
    sample_rate: int
    channels: int
    channel_layout: str = ""
    language: str = ""


@dataclass
class MediaInfo:
    path: str
    duration_s: float = 0.0
    container: str = ""              # ffprobe format_name, e.g. "mov,mp4,m4a,3gp,3g2,mj2"
    size_bytes: int = 0
    bit_rate: int = 0
    has_video: bool = False
    width: int = 0                   # coded size
    height: int = 0
    rotation: int = 0                # degrees from the display matrix (phones)
    fps: float = 0.0
    fps_str: str = ""                # e.g. "30000/1001"
    avg_fps_str: str = ""
    vfr_hint: bool = False           # r_frame_rate and avg_frame_rate disagree: probably variable frame rate
    vcodec: str = ""
    vprofile: str = ""
    pix_fmt: str = ""
    video_streams: int = 0
    audio: list = field(default_factory=list)   # list[AudioStream]
    start_time: float = 0.0

    @property
    def has_audio(self) -> bool:
        return bool(self.audio)

    @property
    def acodec(self) -> str:
        return self.audio[0].codec if self.audio else ""

    @property
    def display_size(self) -> tuple[int, int]:
        """Size as shown (ffmpeg auto-rotates phone video, so 90/270 degree files swap width and height)."""
        if abs(self.rotation) % 180 == 90:
            return self.height, self.width
        return self.width, self.height

    @property
    def is_mp4_family(self) -> bool:
        return "mp4" in self.container or "mov" in self.container

    def stream_signature(self) -> tuple:
        """What must match for two files to be joined without re-encoding."""
        a = self.audio[0] if self.audio else None
        return (self.vcodec, self.vprofile, self.width, self.height, self.pix_fmt, self.fps_str,
                a.codec if a else "", a.sample_rate if a else 0, a.channels if a else 0)

    def summary(self) -> str:
        bits = []
        if self.has_video:
            w, h = self.display_size
            bits.append(f"{w}x{h}")
            if self.fps:
                bits.append(f"{self.fps:.3g} fps")
            bits.append(self.vcodec.upper())
        if self.audio:
            a = self.audio[0]
            bits.append(f"{a.codec.upper()} {a.sample_rate // 1000 if a.sample_rate else '?'} kHz")
        return " · ".join(bits)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["has_audio"] = self.has_audio
        d["display_size"] = list(self.display_size)
        return d


def _rate(s: str) -> float:
    try:
        f = Fraction(s)
        return float(f) if f.denominator else 0.0
    except (ValueError, ZeroDivisionError, TypeError):
        return 0.0


def _rotation(stream: dict) -> int:
    for sd in stream.get("side_data_list", []) or []:
        if "rotation" in sd:
            try:
                return int(round(float(sd["rotation"])))
            except (TypeError, ValueError):
                pass
    tag = (stream.get("tags") or {}).get("rotate")
    try:
        return int(tag) if tag is not None else 0
    except ValueError:
        return 0


def parse_probe(path: str, data: dict) -> MediaInfo:
    fmt = data.get("format") or {}
    info = MediaInfo(path=path)
    info.container = fmt.get("format_name", "")
    info.size_bytes = int(fmt.get("size") or 0)
    info.bit_rate = int(fmt.get("bit_rate") or 0)
    info.start_time = float(fmt.get("start_time") or 0.0)
    durs = []
    if fmt.get("duration"):
        durs.append(float(fmt["duration"]))
    for st in data.get("streams") or []:
        kind = st.get("codec_type")
        disp = st.get("disposition") or {}
        if kind == "video" and not disp.get("attached_pic"):
            info.video_streams += 1
            if info.has_video:
                continue
            info.has_video = True
            info.vcodec = st.get("codec_name", "")
            info.vprofile = st.get("profile", "") or ""
            info.width, info.height = int(st.get("width") or 0), int(st.get("height") or 0)
            info.pix_fmt = st.get("pix_fmt", "") or ""
            info.fps_str = st.get("r_frame_rate", "") or ""
            info.avg_fps_str = st.get("avg_frame_rate", "") or ""
            r, avg = _rate(info.fps_str), _rate(info.avg_fps_str)
            info.fps = avg or r
            info.vfr_hint = bool(r and avg and abs(r - avg) / max(r, avg) > 0.01)
            info.rotation = _rotation(st)
            if st.get("duration"):
                durs.append(float(st["duration"]))
        elif kind == "audio":
            info.audio.append(AudioStream(index=int(st.get("index", 0)), codec=st.get("codec_name", ""),
                                          sample_rate=int(st.get("sample_rate") or 0),
                                          channels=int(st.get("channels") or 0),
                                          channel_layout=st.get("channel_layout", "") or "",
                                          language=(st.get("tags") or {}).get("language", "")))
    info.duration_s = max(durs) if durs else 0.0
    return info


def probe_media(path: str | os.PathLike, tools: fr.FFmpegTools | None = None) -> MediaInfo:
    path = os.fspath(path)
    if not os.path.isfile(path):
        raise ProbeError(f"File not found: {path}")
    tools = tools or fr.require()
    p = fr.run(tools.ffprobe, ["-v", "error", "-print_format", "json", "-show_format", "-show_streams",
                               "-i", path], timeout=60)
    if p.returncode != 0:
        raise ProbeError(f"ffprobe could not read this file: {fr.tail(p.stderr, 3) or p.returncode}")
    try:
        data = json.loads(p.stdout or "{}")
    except ValueError as exc:
        raise ProbeError("ffprobe gave an answer TekStudio could not read") from exc
    info = parse_probe(path, data)
    if not info.has_video and not info.has_audio:
        raise ProbeError("This file has no video or audio TekStudio can use.")
    return info


def parse_keyframes(csv_text: str) -> list[float]:
    """Lines like '2.002000,K__' (pts_time,dts_time,flags or pts_time,flags). Returns sorted keyframe times."""
    out = set()
    for ln in csv_text.splitlines():
        parts = [p.strip() for p in ln.split(",") if p.strip() != ""]
        if not parts or "K" not in parts[-1]:
            continue
        for p in parts[:-1]:
            try:
                out.add(round(float(p), 6))
                break
            except ValueError:
                continue
    return sorted(out)


def probe_keyframes(path: str | os.PathLike, tools: fr.FFmpegTools | None = None, timeout: float = 120) -> list[float]:
    """Keyframe times (seconds) of the first video stream, read from packets (fast, no decoding)."""
    path = os.fspath(path)
    tools = tools or fr.require()
    p = fr.run(tools.ffprobe, ["-v", "error", "-select_streams", "v:0", "-show_entries",
                               "packet=pts_time,dts_time,flags", "-of", "csv=p=0", "-i", path], timeout=timeout)
    if p.returncode != 0:
        raise ProbeError(f"Could not read keyframes: {fr.tail(p.stderr, 3)}")
    return parse_keyframes(p.stdout)


def nearest_keyframe(keyframes: list[float], t: float) -> float:
    if not keyframes:
        return t
    i = bisect.bisect_left(keyframes, t)
    cands = [keyframes[j] for j in (i - 1, i) if 0 <= j < len(keyframes)]
    return min(cands, key=lambda k: abs(k - t))


def prev_keyframe(keyframes: list[float], t: float, tol: float = 1e-3) -> float:
    if not keyframes:
        return t
    i = bisect.bisect_right(keyframes, t + tol)
    return keyframes[i - 1] if i > 0 else keyframes[0]


def on_keyframe(keyframes: list[float], t: float, tol: float) -> bool:
    return bool(keyframes) and abs(nearest_keyframe(keyframes, t) - t) <= tol


def fmt_time(t: float, ms: bool = True) -> str:
    t = max(0.0, float(t))
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    base = f"{int(h)}:{int(m):02d}:" if h >= 1 else f"{int(m)}:"
    return base + (f"{s:06.3f}" if ms else f"{int(s):02d}")
