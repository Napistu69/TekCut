"""Turn a built-in theme plus the user's custom colours into the theme the window actually uses.

Same four options as the other TekTribe tools: Text colour, Accent colour, Background, Buttons. An empty
field means "use the theme's own colour". The background gradient is generated from the chosen colours.
Readability is guarded: text is nudged to at least 4.5:1 on the glass panels and the reader is told when that happened.
No Qt here.
"""
from __future__ import annotations

from dataclasses import replace

from .colour import (clean_hex, contrast, css_rgba, best_on, doctrine_warning, luminance, mix, nudge_to_contrast)
from .palette import COLOUR_KEYS, COLOUR_ROWS, DEFAULT_THEME, THEMES, Theme

TEXT_MIN = 4.5       # normal text on panels
DIM_MIN = 3.5        # secondary text
ACCENT_MIN = 3.0     # accent shapes (progress bars, switches) against the panel
LABELS = {k: label for k, label, _ in COLOUR_ROWS}


def panel_colour(t: Theme) -> str:
    """Estimate of the colour a glass panel shows: the lit part of the picture under the panel tint."""
    brightest = max((g[3] for g in t.glows), key=luminance)
    lit = mix(t.base_top, brightest, 0.30)
    return mix(lit, t.panel_tint, t.panel_alpha / 255)


def _glows(base_top: str, accent: str, action: str) -> tuple:
    warm = mix(accent, action, 0.5)
    return ((0.12, 0.10, 0.58, mix(base_top, accent, 0.80), 205), (0.90, 0.26, 0.50, mix(base_top, action, 0.72), 185),
            (0.58, 1.00, 0.62, mix(base_top, warm, 0.62), 165), (0.45, 0.50, 0.30, mix(accent, "#FFFFFF", 0.25), 52))


def contrast_issues(t: Theme) -> list[str]:
    """Readability problems in a finished theme (used for tests and the Settings note)."""
    p = panel_colour(t)
    checks = [("Text on panels", t.text, p, TEXT_MIN), ("Text on the background", t.text, t.base_top, TEXT_MIN),
              ("Secondary text on panels", t.text_dim, p, DIM_MIN), ("Button text", t.action_text, t.action, TEXT_MIN),
              ("Accent text", t.accent_text, t.accent, TEXT_MIN), ("Accent on panels", t.accent, p, ACCENT_MIN)]
    return [f"{name}: contrast {contrast(fg, bg):.1f}:1 (wanted {need}:1)" for name, fg, bg, need in checks
            if contrast(fg, bg) < need - 0.01]


def build_theme(key: str = DEFAULT_THEME, overrides: dict | None = None) -> tuple[Theme, list[str]]:
    """Returns (theme, notes). Notes are plain-language warnings or adjustments to show next to the colour fields."""
    t = THEMES.get(key, THEMES[DEFAULT_THEME])
    ov = {k: clean_hex((overrides or {}).get(k, "")) for k in COLOUR_KEYS}
    notes: list[str] = []
    if not any(ov.values()):
        return t, notes

    for k, v in ov.items():
        w = doctrine_warning(v)
        if w:
            notes.append(f"{LABELS[k]}: {w}")

    kw: dict = {}
    base, base_top = t.base, t.base_top
    if ov["bg"]:
        b = ov["bg"]
        if luminance(b) > 0.06:
            for i in range(1, 21):
                if luminance(mix(b, "#000000", i / 20)) <= 0.06:
                    b = mix(b, "#000000", i / 20)
                    break
            notes.append("Background: glass themes need a dark background, so it was darkened to " + b + ".")
        base, base_top = b, mix(b, "#FFFFFF", 0.08)
        kw.update(base=b, base_top=base_top, base_bottom=mix(b, "#000000", 0.55), panel_tint=mix(b, "#FFFFFF", 0.05),
                  sidebar_tint=mix(b, "#000000", 0.40), menu_bg=mix(b, "#FFFFFF", 0.07),
                  scrim=css_rgba(mix(b, "#000000", 0.6), 0.56))

    accent = ov["accent"] or t.accent
    action = ov["action"] or t.action
    if ov["accent"] or ov["action"] or ov["bg"]:
        kw.update(glows=_glows(base_top, accent, action),
                  ribbon=(mix(accent, "#FFFFFF", 0.2), mix(action, "#FFFFFF", 0.1)))

    if ov["accent"]:
        a = ov["accent"]
        kw.update(accent=a, accent_hover=mix(a, "#FFFFFF", 0.18), accent_press=mix(a, "#000000", 0.18),
                  accent_soft=css_rgba(a, 0.17), accent_text=best_on(a), accent_fg=a, ok=a, select_bg=css_rgba(a, 0.18),
                  border_hot=css_rgba(mix(a, "#FFFFFF", 0.12), 0.55), border=css_rgba(mix(a, "#FFFFFF", 0.3), 0.13))
    if ov["action"]:
        g = ov["action"]
        kw.update(action=g, action_hover=mix(g, "#FFFFFF", 0.15), action_press=mix(g, "#000000", 0.15), action_text=best_on(g))
    if ov["accent"] or ov["action"]:
        kw["underline"] = (kw.get("accent_hover", t.accent_hover), kw.get("accent", t.accent), t.danger)

    out = replace(t, **kw)
    panel = panel_colour(out)

    # accent must be visible on the panels
    if contrast(out.accent, panel) < ACCENT_MIN:
        a2 = nudge_to_contrast(out.accent, panel, ACCENT_MIN)
        notes.append(f"Accent colour: lightened from {out.accent} to {a2} so it shows up on the panels.")
        out = replace(out, accent=a2, accent_hover=mix(a2, "#FFFFFF", 0.18), accent_press=mix(a2, "#000000", 0.18),
                      accent_text=best_on(a2), accent_soft=css_rgba(a2, 0.17), accent_fg=a2)

    # text: the user's choice, else the theme's, nudged until it is readable
    wanted = ov["text"] or out.text
    need = TEXT_MIN if ov["text"] else 7.0
    txt = nudge_to_contrast(wanted, panel, need)
    txt = nudge_to_contrast(txt, out.base_top, TEXT_MIN)
    if ov["text"] and txt != wanted:
        notes.append(f"Text colour: {wanted} is hard to read on the panels ({contrast(wanted, panel):.1f}:1), "
                     f"so {txt} is used instead. Aim for 4.5:1 or better.")
    if ov["text"] or txt != out.text:
        dim = nudge_to_contrast(mix(txt, panel, 0.36), panel, DIM_MIN)
        out = replace(out, text=txt, text_dim=dim, text_faint=nudge_to_contrast(mix(txt, panel, 0.58), panel, 2.4))
    return out, notes
