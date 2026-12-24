"""Fetch a pinned LGPL ffmpeg into vendor/ffmpeg/ (SHA-256 checked, then the build config is checked for GPL flags).

    python tools/fetch_ffmpeg.py                 # Windows build (win64-lgpl-shared), same pin as TekShift/TekGrab
    python tools/fetch_ffmpeg.py --platform linux64

One dated BtbN release, so the file, its checksum and its source stay findable. Only builds and CI use this;
TekCut itself never downloads anything."""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BTBN_RELEASE = "autobuild-2026-12-24-14-01"
BTBN = f"https://github.com/BtbN/FFmpeg-Builds/releases/download/{BTBN_RELEASE}"
BTBN_RELEASE_PAGE = f"https://github.com/BtbN/FFmpeg-Builds/releases/tag/{BTBN_RELEASE}"
FFMPEG_BUILD = "n9.1-58-gdc3fa0e87b"
PINS = {
    "win64": (f"ffmpeg-{FFMPEG_BUILD}-win64-lgpl-shared-9.1.zip",
              "ef7f4a6d1a268cdff484d0d92d44746401b04aa2bfa6d3da08fd56f84417b9e5"),
    "linux64": (f"ffmpeg-{FFMPEG_BUILD}-linux64-lgpl-9.1.tar.xz",
                "bda6530b9428ab063f10e3277b9d18f5390821d68bb7d42ec65578b7a9cb920d"),
}
GPL_FLAGS = ("--enable-gpl", "--enable-nonfree", "--enable-libx264", "--enable-libx265", "--enable-librubberband",
             "--enable-libvidstab", "--enable-libfdk-aac")


def gpl_flags_in(blob: bytes) -> list[str]:
    m = re.search(rb"--prefix=[^\x00\n]{100,}", blob)
    conf = m.group(0).decode("latin-1") if m else ""
    return [f for f in GPL_FLAGS if re.search(re.escape(f) + r"(\s|$)", conf)]


def fetch(platform: str = "win64", dest: Path = ROOT / "vendor" / "ffmpeg") -> Path:
    asset, sha = PINS[platform]
    req = urllib.request.Request(f"{BTBN}/{asset}", headers={"User-Agent": "TekCut-build"})
    with urllib.request.urlopen(req, timeout=600) as r:  # noqa: S310 - fixed https URL
        blob = r.read()
    got = hashlib.sha256(blob).hexdigest()
    if got != sha:
        raise SystemExit(f"SHA-256 mismatch for {asset}: expected {sha}, got {got}")
    tmp = dest.with_name(dest.name + ".new")
    shutil.rmtree(tmp, ignore_errors=True)
    (tmp / "bin").mkdir(parents=True)
    keep = {"ffmpeg.exe", "ffprobe.exe", "ffmpeg", "ffprobe"}
    if asset.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(blob)) as zf:
            for member in zf.namelist():
                parts = member.split("/")
                base = parts[-1]
                if len(parts) >= 2 and parts[-2] == "bin" and (base.endswith(".dll") or base in keep):
                    (tmp / "bin" / base).write_bytes(zf.read(member))
                elif base == "LICENSE.txt" and len(parts) <= 2:
                    (tmp / "LICENSE.txt").write_bytes(zf.read(member))
    else:
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:xz") as tf:
            for m in tf.getmembers():
                parts = m.name.split("/")
                base = parts[-1]
                if m.isfile() and len(parts) >= 2 and parts[-2] == "bin" and base in keep:
                    out = tmp / "bin" / base
                    out.write_bytes(tf.extractfile(m).read())
                    out.chmod(0o755)
                elif m.isfile() and base == "LICENSE.txt" and len(parts) <= 2:
                    (tmp / "LICENSE.txt").write_bytes(tf.extractfile(m).read())
    exe = tmp / "bin" / ("ffmpeg.exe" if platform == "win64" else "ffmpeg")
    if not exe.is_file():
        raise SystemExit("ffmpeg missing from the archive")
    bad = gpl_flags_in(exe.read_bytes())
    lic = (tmp / "LICENSE.txt").read_text(encoding="utf-8", errors="replace") if (tmp / "LICENSE.txt").exists() else ""
    if bad or "Lesser" not in lic:
        raise SystemExit(f"Not an LGPL build: GPL flags {bad}, LGPL licence text present: {'Lesser' in lic}")
    (tmp / "SOURCE.txt").write_text(
        f"Build: {asset}\nSHA-256: {sha}\nFrom: {BTBN}/{asset}\nBtbN release (dated): {BTBN_RELEASE_PAGE}\n"
        f"Build scripts: https://github.com/BtbN/FFmpeg-Builds/tree/{BTBN_RELEASE}\n"
        f"FFmpeg source: https://github.com/FFmpeg/FFmpeg/commit/{FFMPEG_BUILD.split('-g')[-1]} and "
        "https://ffmpeg.org/download.html\nLicence: LGPL v3 or later (configured --enable-version3, no --enable-gpl, "
        "no --enable-nonfree)\n", encoding="utf-8")
    shutil.rmtree(dest, ignore_errors=True)
    tmp.rename(dest)
    if platform != "win64":
        p = subprocess.run([str(dest / "bin" / "ffmpeg"), "-hide_banner", "-version"], capture_output=True, text=True)
        if p.returncode != 0 or any(f in p.stdout for f in ("--enable-gpl", "--enable-nonfree")):
            raise SystemExit("downloaded ffmpeg failed its own licence check")
    return dest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--platform", choices=sorted(PINS), default="win64")
    ap.add_argument("--dest", default=str(ROOT / "vendor" / "ffmpeg"))
    a = ap.parse_args()
    d = fetch(a.platform, Path(a.dest))
    print((d / "SOURCE.txt").read_text(encoding="utf-8"))
    sys.exit(0)
