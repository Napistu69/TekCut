"""Update check. This is the ONLY network code in the app.

It runs only when you click "Check updates" (or switch the startup check on in Settings). It does one
HTTPS GET to the public GitHub releases API, sends no data about you or your files, and never downloads or
installs anything: it just tells you a newer version exists and offers to open the release page in your browser.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import APP_VERSION, URL_GITHUB, URL_LATEST_API, URL_RELEASES

NEWER, LATEST, NO_RELEASES, ERROR = "newer", "latest", "no_releases", "error"


@dataclass
class UpdateResult:
    status: str
    message: str
    current: str = APP_VERSION
    latest: str = ""
    url: str = URL_RELEASES

    @property
    def update_available(self) -> bool:
        return self.status == NEWER


_VER = re.compile(r"^\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[-+._ ]*(.*))?$", re.I)


def parse_version(tag: str):
    """'v1.2.3' -> sortable key. A pre-release suffix ('1.2.0-rc1') sorts below the plain release."""
    m = _VER.match(tag or "")
    if not m:
        return None
    major, minor, patch, rest = m.groups()
    return (int(major), int(minor or 0), int(patch or 0), 0 if rest else 1, rest or "")


def is_newer(latest_tag: str, current: str = APP_VERSION) -> bool:
    a, b = parse_version(latest_tag), parse_version(current)
    return bool(a and b and a > b)


def _safe_release_url(url: str) -> str:
    """Only ever offer a page on this project's GitHub repo."""
    return url if isinstance(url, str) and url.startswith(URL_GITHUB + "/") else URL_RELEASES


def check_latest(current: str = APP_VERSION, api_url: str = URL_LATEST_API, timeout: float = 8.0) -> UpdateResult:
    req = urllib.request.Request(api_url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"TekStudio/{current}",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read(1_000_000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code == 404:
            return UpdateResult(NO_RELEASES, "You're on the latest version (no releases published yet).", current)
        if exc.code in (403, 429):
            return UpdateResult(ERROR, "GitHub is rate-limiting update checks right now. Try again later.", current)
        return UpdateResult(ERROR, f"GitHub answered with HTTP {exc.code}.", current)
    except (urllib.error.URLError, OSError, TimeoutError):
        return UpdateResult(ERROR, "Couldn't reach GitHub (offline or blocked). Nothing was changed.", current)
    except ValueError:
        return UpdateResult(ERROR, "GitHub sent a reply this version can't read.", current)

    tag = str(data.get("tag_name") or "") if isinstance(data, dict) else ""
    if not parse_version(tag):
        return UpdateResult(ERROR, "The latest release has a tag this version can't compare.", current, tag)
    url = _safe_release_url(data.get("html_url"))
    if is_newer(tag, current):
        return UpdateResult(NEWER, f"Version {tag.lstrip('vV')} is available (you have {current}).", current, tag, url)
    return UpdateResult(LATEST, f"You're on the latest version ({current}).", current, tag, url)
