"""Finding ffmpeg, asking it what it can do, and running exports.

Rules that hold for every call TekStudio makes:
  * ffmpeg and ffprobe run as separate programs. Nothing links libav*, so our MIT code stays clean and the LGPL
    FFmpeg files stay replaceable.
  * Every input gets -protocol_whitelist file,crypto,data,pipe in front of its -i (build_cmd does it, and the
    tests check every command we build). The LGPL build can speak http, ssh, srt and more; the whitelist is
    what keeps the render engine 100% offline.
  * Exports write to a temporary file next to the destination and are renamed only when ffmpeg finishes
    cleanly. Cancel stops ffmpeg and deletes the partial file. Every export is logged locally (never uploaded).
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from .paths import config_dir, export_log_path

PROTOCOL_WHITELIST = "file,crypto,data,pipe"
WHITELIST_ARGS = ("-protocol_whitelist", PROTOCOL_WHITELIST)

EXE = ".exe" if sys.platform == "win32" else ""
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Encoders tried at start-up, in the order TekStudio prefers them (first working one wins per codec).
HW_ENCODERS = ("h264_nvenc", "hevc_nvenc", "h264_qsv", "hevc_qsv", "h264_amf", "hevc_amf", "h264_videotoolbox",
               "h264_vaapi")
SW_ENCODERS = ("libopenh264", "libsvtav1", "libvpx", "mpeg4", "libx264")   # libx264 only if YOU added a GPL ffmpeg
AUDIO_ENCODERS = ("aac", "libmp3lame", "libopus")
H264_ORDER = ("h264_nvenc", "h264_qsv", "h264_amf", "h264_videotoolbox", "h264_vaapi", "libopenh264", "libx264")

ENCODER_LABELS = {
    "h264_nvenc": "NVIDIA NVENC (fast GPU)", "hevc_nvenc": "NVIDIA NVENC HEVC (fast GPU)",
    "h264_qsv": "Intel Quick Sync (fast GPU)", "hevc_qsv": "Intel Quick Sync HEVC (fast GPU)",
    "h264_amf": "AMD AMF (fast GPU)", "hevc_amf": "AMD AMF HEVC (fast GPU)",
    "h264_videotoolbox": "Apple VideoToolbox (fast GPU)", "h264_vaapi": "VA-API (Linux GPU)",
    "libopenh264": "Software fallback (OpenH264, CPU)", "libsvtav1": "Software AV1 (SVT-AV1, CPU)",
    "libvpx": "Software VP8 (CPU)", "mpeg4": "Software fallback (MPEG-4, CPU)",
    "libx264": "x264 from your own GPL ffmpeg (CPU, high quality)",
}

# Filters the compiler may need. Checked against the real build at start-up.
NEEDED_FILTERS = ("trim", "atrim", "setpts", "asetpts", "concat", "scale", "crop", "pad", "split", "overlay",
                  "setsar", "fps", "format", "anullsrc", "aformat")


class FFmpegMissing(RuntimeError):
    pass


@dataclass(frozen=True)
class FFmpegTools:
    ffmpeg: str
    ffprobe: str
    source: str            # "env" | "bundled" | "vendor" | "path"

    def fingerprint(self) -> str:
        try:
            st = os.stat(self.ffmpeg)
            return f"{os.path.abspath(self.ffmpeg)}|{st.st_size}|{int(st.st_mtime)}"
        except OSError:
            return self.ffmpeg


def _pair(folder: Path):
    ff, fp = folder / f"ffmpeg{EXE}", folder / f"ffprobe{EXE}"
    return (str(ff), str(fp)) if ff.is_file() and fp.is_file() else None


def candidate_dirs() -> list[tuple[str, Path]]:
    """Where to look, best first: TEKSTUDIO_FFMPEG_DIR, next to the exe (installer / portable zip, including
    PyInstaller's _internal folder), the project's vendor/ffmpeg/bin (development), then PATH."""
    out: list[tuple[str, Path]] = []
    env = os.environ.get("TEKSTUDIO_FFMPEG_DIR")
    if env:
        out.append(("env", Path(env)))
    exe_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else None
    meipass = getattr(sys, "_MEIPASS", None)
    for base in [p for p in (Path(meipass) if meipass else None, exe_dir) if p]:
        for sub in ("ffmpeg/bin", "ffmpeg", "."):
            out.append(("bundled", base / sub))
    repo = Path(__file__).resolve().parents[3]
    out.append(("vendor", repo / "vendor" / "ffmpeg" / "bin"))
    return out


def locate() -> FFmpegTools | None:
    for source, folder in candidate_dirs():
        pair = _pair(folder)
        if pair:
            return FFmpegTools(pair[0], pair[1], source)
    ff, fp = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if ff and fp:
        return FFmpegTools(ff, fp, "path")
    return None


def require() -> FFmpegTools:
    t = locate()
    if t is None:
        raise FFmpegMissing("ffmpeg and ffprobe were not found. The installer and portable zip include them; "
                            "for a source checkout run: python tools/fetch_ffmpeg.py")
    return t


def build_cmd(binary: str, args: list[str] | tuple[str, ...]) -> list[str]:
    """[binary, -hide_banner, ..., args] with the protocol whitelist inserted before EVERY -i.

    ffprobe takes the input as -i too (we always pass it that way), so this one function guards both tools."""
    cmd = [binary, "-hide_banner"]
    if os.path.basename(binary).lower().startswith("ffmpeg"):
        cmd.append("-nostdin")
    args = list(args)
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-i":
            already = len(cmd) >= 2 and cmd[-2] == "-protocol_whitelist"
            if not already:
                cmd.extend(WHITELIST_ARGS)
        cmd.append(a)
        i += 1
    if "-i" not in args and os.path.basename(binary).lower().startswith("ffprobe"):
        raise ValueError("ffprobe calls must pass their input with -i so the protocol whitelist applies")
    return cmd


def whitelist_ok(cmd: list[str]) -> bool:
    """True when every -i in cmd is directly preceded by -protocol_whitelist file,crypto,data,pipe."""
    for n, a in enumerate(cmd):
        if a == "-i" and not (n >= 2 and cmd[n - 2] == "-protocol_whitelist" and cmd[n - 1] == PROTOCOL_WHITELIST):
            return False
    return True


def run(binary: str, args: list[str], timeout: float | None = 60, check: bool = False,
        text: bool = True) -> subprocess.CompletedProcess:
    cmd = build_cmd(binary, args)
    assert whitelist_ok(cmd)
    p = subprocess.run(cmd, capture_output=True, text=text, timeout=timeout, creationflags=NO_WINDOW,
                       encoding="utf-8" if text else None, errors="replace" if text else None)
    if check and p.returncode != 0:
        raise RuntimeError(f"{os.path.basename(binary)} failed ({p.returncode}): {tail(p.stderr)}")
    return p


def tail(s: str, n: int = 6) -> str:
    lines = [ln for ln in (s or "").strip().splitlines() if ln.strip()]
    return "\n".join(lines[-n:])


# ------------------------------------------------------------------------------------------- what the build is
def version_line(tools: FFmpegTools) -> str:
    p = run(tools.ffmpeg, ["-version"], timeout=20)
    return (p.stdout.splitlines() or [""])[0]


def buildconf(tools: FFmpegTools) -> str:
    p = run(tools.ffmpeg, ["-version"], timeout=20)
    m = re.search(r"^configuration:(.*)$", p.stdout, re.M)
    return m.group(1).strip() if m else ""


GPL_FLAGS = ("--enable-gpl", "--enable-nonfree", "--enable-libx264", "--enable-libx265", "--enable-librubberband",
             "--enable-libvidstab", "--enable-libfdk-aac")


def license_report(tools: FFmpegTools) -> dict:
    conf = buildconf(tools)
    hits = [f for f in GPL_FLAGS if re.search(re.escape(f) + r"(\s|$)", conf)]
    return {"lgpl": not hits, "gpl_flags_found": hits, "version3": "--enable-version3" in conf}


def parse_filters(text: str) -> set[str]:
    names = set()
    for ln in text.splitlines():
        m = re.match(r"^\s[A-Z.|]{2,3}\s+(\w+)\s+\S*->\S*", ln)
        if m:
            names.add(m.group(1))
    return names


def parse_encoders(text: str) -> set[str]:
    names = set()
    seen_rule = False
    for ln in text.splitlines():
        if ln.strip().startswith("------"):
            seen_rule = True
            continue
        m = re.match(r"^\s([VAS][A-Z.]{5})\s+(\S+)", ln)
        if seen_rule and m:
            names.add(m.group(2))
    return names


def _encode_test_args(enc: str) -> list[str]:
    src = ["-f", "lavfi", "-i", "color=c=black:s=256x144:r=30:d=0.2"]
    tailargs = ["-frames:v", "1", "-an", "-f", "null", "-"]
    if enc == "h264_vaapi":
        dev = "/dev/dri/renderD128"
        return ["-vaapi_device", dev, *src, "-vf", "format=nv12,hwupload", "-c:v", enc, *tailargs]
    pix = {"h264_qsv": "nv12", "hevc_qsv": "nv12"}.get(enc, "yuv420p")
    return [*src, "-pix_fmt", pix, "-c:v", enc, *tailargs]


def test_encoder(tools: FFmpegTools, enc: str, timeout: float = 20) -> bool:
    try:
        p = run(tools.ffmpeg, ["-v", "error", *_encode_test_args(enc)], timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return False
    return p.returncode == 0


@dataclass
class Capabilities:
    ffmpeg: str = ""
    fingerprint: str = ""
    version: str = ""
    lgpl: bool = False
    gpl_flags_found: list = field(default_factory=list)
    filters: list = field(default_factory=list)
    encoders_present: list = field(default_factory=list)
    encoders_working: list = field(default_factory=list)
    probed_at: float = 0.0

    def has_filter(self, name: str) -> bool:
        return name in self.filters

    def works(self, enc: str) -> bool:
        return enc in self.encoders_working

    def best_h264(self) -> str | None:
        return next((e for e in H264_ORDER if e in self.encoders_working), None)

    def best_video(self) -> str | None:
        """Best working encoder for MP4 social presets: H.264 first, MPEG-4 as the last resort."""
        return self.best_h264() or ("mpeg4" if "mpeg4" in self.encoders_working else None)

    def missing_needed_filters(self) -> list[str]:
        return [f for f in NEEDED_FILTERS if f not in self.filters]


def encoder_label(enc: str | None) -> str:
    if not enc:
        return "No working video encoder found"
    return ENCODER_LABELS.get(enc, enc)


def _cache_paths(cache_dir: Path) -> tuple[Path, Path]:
    return cache_dir / "filters_available.json", cache_dir / "encoders_working.json"


def _write_json_atomic(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def load_cached(tools: FFmpegTools, cache_dir: Path | None = None) -> Capabilities | None:
    fpath, epath = _cache_paths(cache_dir or config_dir())
    try:
        f = json.loads(fpath.read_text(encoding="utf-8"))
        e = json.loads(epath.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if f.get("fingerprint") != tools.fingerprint() or e.get("fingerprint") != tools.fingerprint():
        return None
    return Capabilities(ffmpeg=tools.ffmpeg, fingerprint=tools.fingerprint(), version=e.get("version", ""),
                        lgpl=bool(e.get("lgpl")), gpl_flags_found=list(e.get("gpl_flags_found", [])),
                        filters=sorted(f.get("filters", [])), encoders_present=list(e.get("present", [])),
                        encoders_working=list(e.get("working", [])), probed_at=float(e.get("probed_at", 0)))


def probe_capabilities(tools: FFmpegTools | None = None, cache_dir: Path | None = None, force: bool = False,
                       encoders: tuple[str, ...] | None = None) -> Capabilities:
    """What this ffmpeg can really do on this PC. Cached in filters_available.json and encoders_working.json
    (re-probed when the ffmpeg file changes). Each hardware/software encoder gets a 1-frame test encode, so a
    GPU encoder that is compiled in but has no driver or card behind it is never offered."""
    tools = tools or require()
    cache_dir = cache_dir or config_dir()
    if not force:
        cached = load_cached(tools, cache_dir)
        if cached is not None:
            return cached
    filters = parse_filters(run(tools.ffmpeg, ["-filters"], timeout=30).stdout)
    present = parse_encoders(run(tools.ffmpeg, ["-encoders"], timeout=30).stdout)
    wanted = [e for e in (encoders or (HW_ENCODERS + SW_ENCODERS)) if e in present]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = dict(zip(wanted, pool.map(lambda e: test_encoder(tools, e), wanted)))
    working = [e for e in wanted if results.get(e)]
    working += [a for a in AUDIO_ENCODERS if a in present]
    lic = license_report(tools)
    caps = Capabilities(ffmpeg=tools.ffmpeg, fingerprint=tools.fingerprint(), version=version_line(tools),
                        lgpl=lic["lgpl"], gpl_flags_found=lic["gpl_flags_found"], filters=sorted(filters),
                        encoders_present=sorted(e for e in present if e in HW_ENCODERS + SW_ENCODERS + AUDIO_ENCODERS),
                        encoders_working=working, probed_at=time.time())
    fpath, epath = _cache_paths(cache_dir)
    _write_json_atomic(fpath, {"fingerprint": caps.fingerprint, "ffmpeg": caps.ffmpeg, "filters": caps.filters})
    _write_json_atomic(epath, {"fingerprint": caps.fingerprint, "ffmpeg": caps.ffmpeg, "version": caps.version,
                               "lgpl": caps.lgpl, "gpl_flags_found": caps.gpl_flags_found,
                               "present": caps.encoders_present, "working": caps.encoders_working,
                               "tested": wanted, "probed_at": caps.probed_at})
    return caps


# ------------------------------------------------------------------------------------------------ export runner
@dataclass
class Step:
    """One ffmpeg run. args exclude the binary; output is the file this step writes (or None)."""
    args: list
    duration_s: float          # media time this step produces (for progress weighting)
    label: str = ""


@dataclass
class Progress:
    fraction: float            # 0..1 over the whole export
    eta_s: float | None
    step: int
    steps: int
    speed: str = ""


class ExportCancelled(RuntimeError):
    pass


class ExportFailed(RuntimeError):
    pass


def temp_output_for(final: Path) -> Path:
    """Hidden temp name in the destination folder with the same extension, so the muxer is the same and the final
    rename is atomic on the same drive."""
    final = Path(final)
    return final.with_name(f".{final.stem}.tekstudio-part-{uuid.uuid4().hex[:8]}{final.suffix}")


OUTPUT_TOKEN = "{OUTPUT}"


def parse_progress_line(line: str, state: dict) -> None:
    if "=" in line:
        k, v = line.strip().split("=", 1)
        state[k] = v


def out_time_s(state: dict) -> float | None:
    for key in ("out_time_us", "out_time_ms"):          # both are microseconds in ffmpeg (historical naming)
        v = state.get(key)
        if v and v.lstrip("-").isdigit():
            return max(0.0, int(v) / 1_000_000)
    return None


class ExportRunner:
    """Runs a list of Steps. The last step's {OUTPUT} token becomes a temp file that is renamed to the final path
    only on success. Thread-safe cancel(). Never overwrites an input file."""

    def __init__(self, tools: FFmpegTools, steps: list[Step], output: str | os.PathLike,
                 on_progress: Callable[[Progress], None] | None = None, inputs: list[str] | None = None,
                 log_path: Path | None = None, cleanup: list[Path] | None = None):
        self.tools, self.steps, self.output = tools, steps, Path(output)
        self.on_progress = on_progress
        self.inputs = [os.path.abspath(p) for p in (inputs or [])]
        self.log_path = log_path or export_log_path()
        self.cleanup = list(cleanup or [])
        self._proc: subprocess.Popen | None = None
        self._cancel = threading.Event()
        self._lock = threading.Lock()
        self.temp: Path | None = None
        self.commands: list[list[str]] = []

    def cancel(self) -> None:
        self._cancel.set()
        with self._lock:
            p = self._proc
        if p is not None and p.poll() is None:
            try:
                p.terminate()
            except OSError:
                pass
            kill_after(self)

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def _log(self, text: str) -> None:
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as fh:
                fh.write(text.rstrip() + "\n")
        except OSError:
            pass

    def run(self) -> Path:
        final = self.output.resolve() if self.output.parent.exists() else self.output
        if os.path.abspath(final) in self.inputs:
            raise ExportFailed("The export would replace one of your source files. Pick another name.")
        final.parent.mkdir(parents=True, exist_ok=True)
        self.temp = temp_output_for(final)
        total = sum(max(s.duration_s, 0.001) for s in self.steps) or 1.0
        done_before = 0.0
        started = time.monotonic()
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self._log(f"\n=== {stamp}  export -> {final}")
        try:
            for n, step in enumerate(self.steps):
                if self._cancel.is_set():
                    raise ExportCancelled("Export cancelled")
                prep = getattr(step, "prepare", None)
                if callable(prep):
                    prep()
                if not step.args:
                    continue
                args = [str(self.temp) if a == OUTPUT_TOKEN else a for a in step.args]
                args = ["-y", "-nostats", "-progress", "pipe:1", "-loglevel", "error", *args]
                cmd = build_cmd(self.tools.ffmpeg, args)
                assert whitelist_ok(cmd)
                self.commands.append(cmd)
                self._log("$ " + (subprocess.list2cmdline(cmd) if sys.platform == "win32" else shlex.join(cmd)))
                self._run_one(cmd, step, n, done_before, total, started)
                done_before += max(step.duration_s, 0.001)
            if self._cancel.is_set():
                raise ExportCancelled("Export cancelled")
            if not self.temp.is_file() or self.temp.stat().st_size == 0:
                raise ExportFailed("ffmpeg finished but wrote no file.")
            os.replace(self.temp, final)
            self._log(f"OK  {final}  ({time.monotonic() - started:.1f} s)")
            if self.on_progress:
                self.on_progress(Progress(1.0, 0.0, len(self.steps), len(self.steps)))
            return final
        except ExportCancelled:
            self._log("CANCELLED")
            raise
        except Exception as exc:
            self._log(f"FAILED  {exc}")
            raise
        finally:
            self._remove(self.temp)
            for p in self.cleanup:
                self._remove(p)

    @staticmethod
    def _remove(p: Path | None) -> None:
        if p is None:
            return
        try:
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            elif p.exists():
                p.unlink()
        except OSError:
            pass

    def _run_one(self, cmd, step: Step, n: int, done_before: float, total: float, started: float) -> None:
        with self._lock:
            if self._cancel.is_set():
                raise ExportCancelled("Export cancelled")
            self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                          text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        proc = self._proc
        err_lines: list[str] = []
        t = threading.Thread(target=lambda: err_lines.extend(proc.stderr), daemon=True)
        t.start()
        state: dict = {}
        for line in proc.stdout:
            parse_progress_line(line, state)
            if line.startswith("progress=") and self.on_progress:
                cur = min(out_time_s(state) or 0.0, step.duration_s)
                frac = min(0.999, (done_before + cur) / total)
                el = time.monotonic() - started
                eta = (el / frac - el) if frac > 0.02 else None
                self.on_progress(Progress(frac, eta, n + 1, len(self.steps), state.get("speed", "").strip()))
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        t.join(timeout=5)
        with self._lock:
            self._proc = None
        if self._cancel.is_set():
            raise ExportCancelled("Export cancelled")
        if proc.returncode != 0:
            msg = tail("".join(err_lines)) or f"exit code {proc.returncode}"
            self._log(msg)
            raise ExportFailed(f"ffmpeg stopped with an error: {msg}")


def kill_after(runner: ExportRunner, grace: float = 5.0) -> None:
    """Escalate a cancel to a hard kill if ffmpeg ignores terminate()."""
    def _k():
        time.sleep(grace)
        p = runner._proc
        if p is not None and p.poll() is None:
            p.kill()
    threading.Thread(target=_k, daemon=True).start()


def caps_dict(c: Capabilities) -> dict:
    return asdict(c)
