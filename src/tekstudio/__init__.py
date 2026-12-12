"""TekStudio: a small, fast, offline video editor for the TekTribe.

v0.1 is Quick Cut: open a video, mark in and out, split, merge, and export. Exports are a lossless stream copy
whenever the cuts and codecs allow it, and a re-encode (graphics card first, then software) when you reframe for
vertical/square video or pick a social preset.

100% local: no telemetry, no account, no cloud, no watermark. ffmpeg runs as a separate program and is only ever
allowed to open local files (-protocol_whitelist file,crypto,data,pipe). The only network code lives in
updates.py and runs only when you click "Check for updates".
"""

APP_NAME = "TekStudio"
APP_VERSION = "0.1.0"          # single source of truth: the exe resource, installer and build spec read this
APP_USER_MODEL_ID = "TekTribe.TekStudio"
APP_COPYRIGHT = "Copyright (c) 2026 TekTribe / Napištu"
APP_LICENSE = "MIT"

GITHUB_REPO = "Napistu69/TekStudio"
URL_GITHUB = f"https://github.com/{GITHUB_REPO}"
URL_RELEASES = f"{URL_GITHUB}/releases"
URL_OVERSEER = "https://overseer.ae"
URL_LATEST_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
