"""Colour maths and the Colour Doctrine check. No Qt here, so it is easy to test.

Ported from the helpers in the other TekTribe tools (theme.py: mix, luminance, contrast, best_on, clean_hex,
doctrine_warning) so a hex colour means the same thing in every app.

Colour Doctrine (FND-004 v1.4): red, orange, gold and amber are the positive "SoL" band. Violet / ultraviolet,
magenta, chrome, electric ice-blue and glitch are the corruption band and are never used as a primary or accent colour.
"""
from __future__ import annotations

import colorsys
import re

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def clean_hex(value) -> str:
    """'#1fb88a' / '1FB88A' -> '#1FB88A'. Anything else -> ''."""
    value = (value or "").strip() if isinstance(value, str) else ""
    if re.match(r"^[0-9a-fA-F]{6}$", value):
        value = "#" + value
    return value.upper() if HEX_RE.match(value) else ""


def rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def to_hex(c) -> str:
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(v)))) for v in c)


def mix(a: str, b: str, t: float) -> str:
    """t=0 -> a, t=1 -> b."""
    ra, rb = rgb(a), rgb(b)
    return to_hex([ra[i] + (rb[i] - ra[i]) * t for i in range(3)])


def css_rgba(h: str, alpha: float) -> str:
    r, g, b = rgb(h)
    return f"rgba({r},{g},{b},{alpha:.3f})"


def luminance(h: str) -> float:
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def is_dark(h: str) -> bool:
    return luminance(h) < 0.25


def best_on(bg: str) -> str:
    """Near-black or white, whichever reads better on bg."""
    return "#140E04" if contrast("#140E04", bg) >= contrast("#FFFFFF", bg) else "#FFFFFF"


def hls(h: str) -> tuple[float, float, float]:
    """(hue 0-360, lightness 0-1, saturation 0-1)"""
    r, g, b = (c / 255 for c in rgb(h))
    hue, light, sat = colorsys.rgb_to_hls(r, g, b)
    return hue * 360, light, sat


def nudge_to_contrast(fg: str, bg: str, need: float) -> str:
    """Move fg toward white (dark bg) or black (light bg) until it reads at `need`:1 on bg. Keeps hue as far as possible."""
    if contrast(fg, bg) >= need:
        return fg
    target = "#FFFFFF" if luminance(bg) < 0.4 else "#000000"
    for i in range(1, 21):
        c = mix(fg, target, i / 20)
        if contrast(c, bg) >= need:
            return c
    return target


def corruption_band(h: str) -> str | None:
    """Name of the corruption band a colour sits in, or None. Used to warn on custom colours."""
    if not HEX_RE.match(h or ""):
        return None
    hue, light, sat = hls(h)
    if sat > 0.25 and 0.12 < light < 0.9 and 265 <= hue <= 345:
        return "violet / ultraviolet / magenta"
    if sat > 0.55 and 0.45 <= light < 0.9 and 185 <= hue < 265:
        return "electric ice-blue"
    return None


def doctrine_warning(h: str) -> str | None:
    band = corruption_band(h)
    if band:
        return f"This colour sits in the {band} band the Color Doctrine reserves for the corruption tier."
    return None


def off_doctrine_hue(h: str) -> bool:
    """Strict test used for the built-in TekTribe themes: no blue, violet or magenta tint anywhere (hue 200-345).
    Near-black shades (lightness under 10%) are ignored: the old Void theme's blue-black #07090C is not a visible colour."""
    hue, light, sat = hls(h)
    return light >= 0.10 and sat > 0.25 and 200 <= hue <= 345
