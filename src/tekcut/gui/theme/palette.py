"""Colour tokens for the glass themes, plus the user's saved appearance choices.

No Qt imports here, so this file can be tested and read without a display.

The built-in TekTribe themes are the glass versions of the colour themes the other TekTribe tools offer
(Emerald forest, Forest, Void, High contrast), the warm default "Ember" and "Jungle" (Napištu's preset: text
#FFFFFF, accent #55FF00, background #00AA00, buttons #00FF7F, as deep forest-green glass).
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .colour import clean_hex


@dataclass(frozen=True)
class Theme:
    key: str
    label: str
    tagline: str
    doctrine: bool       # True = follows the Colour Doctrine (no blue / violet / magenta anywhere)
    # window base + background art
    base: str
    base_top: str        # top of the plain (no picture) gradient
    base_bottom: str
    glows: tuple         # (x, y, radius, "#rrggbb", alpha) soft light pools for the picture
    ribbon: tuple        # two colours for the flowing ribbons in the picture
    texture: str         # "grain" | "diagonal"
    # glass
    panel_tint: str
    panel_alpha: int     # 0-255
    sidebar_tint: str
    sidebar_alpha: int
    border: str          # rgba() css for 1px panel borders
    border_hot: str      # rgba() used on hover / selected
    highlight: int       # alpha of the bright hairline along the top edge of a panel
    glow_always: bool    # cards carry a faint glowing border all the time
    # text
    text: str
    text_dim: str
    text_faint: str
    # accent = progress bars, selection, chips, switches.  action = the main buttons (the old apps' "Buttons")
    accent: str
    accent_hover: str
    accent_press: str
    accent_text: str     # text on top of the accent colour
    accent_soft: str     # translucent accent fill (rgba css)
    action: str
    action_hover: str
    action_press: str
    action_text: str
    underline: tuple     # three colours of the gradient line under the link bar
    # states
    ok: str
    warn: str
    danger: str
    # controls
    field_bg: str
    field_border: str
    hover_bg: str
    select_bg: str
    menu_bg: str         # opaque colour for combo popups
    scrim: str           # rgba css behind modals
    accent_fg: str = ""  # accent used as TEXT/ICON colour on glass ("" = same as accent). Jungle: #00FF7F

    def __post_init__(self):
        if not self.accent_fg:
            object.__setattr__(self, "accent_fg", self.accent)


def _theme(**kw) -> Theme:
    kw.setdefault("texture", "grain")
    kw.setdefault("highlight", 44)
    kw.setdefault("glow_always", False)
    kw.setdefault("panel_alpha", 150)
    kw.setdefault("sidebar_alpha", 178)
    kw.setdefault("accent_text", "#140E04")
    kw.setdefault("action_text", "#140E04")
    kw.setdefault("danger", "#E5573B")
    kw.setdefault("doctrine", True)
    return Theme(**kw)


EMBER = _theme(
    key="ember", label="Ember", tagline="Deep dark with ember and gold",
    base="#0C0805", base_top="#1A100A", base_bottom="#070402",
    glows=((0.12, 0.10, 0.55, "#B5481B", 205), (0.90, 0.25, 0.50, "#B8741F", 185),
           (0.60, 1.00, 0.62, "#8E2A12", 170), (0.45, 0.50, 0.30, "#E8B85A", 58)),
    ribbon=("#E8B85A", "#E0602A"),
    panel_tint="#1A110B", sidebar_tint="#0B0704", sidebar_alpha=182,
    border="rgba(255,196,120,0.10)", border_hot="rgba(240,170,80,0.55)", glow_always=True,
    text="#F4EBDD", text_dim="#B8A68F", text_faint="#7E6E5C",
    accent="#E08A2E", accent_hover="#EE9C45", accent_press="#C4741F", accent_soft="rgba(224,138,46,0.17)",
    action="#D9A441", action_hover="#E8B85A", action_press="#C28F32",
    underline=("#E8B85A", "#E08A2E", "#E5573B"),
    ok="#E8B85A", warn="#F3C58C", danger="#E5573B",
    field_bg="rgba(255,236,210,0.055)", field_border="rgba(255,200,130,0.13)",
    hover_bg="rgba(255,214,160,0.075)", select_bg="rgba(240,170,80,0.15)",
    menu_bg="#1C130C", scrim="rgba(8,4,2,0.55)",
)

EMERALD_GLASS = _theme(
    key="emerald", label="Emerald Forest", tagline="Old default, in glass",
    base="#05120D", base_top="#0C2A1F", base_bottom="#030A07",
    glows=((0.12, 0.10, 0.58, "#157A5A", 205), (0.90, 0.28, 0.50, "#0E5A44", 190),
           (0.55, 1.00, 0.62, "#8A6420", 150), (0.45, 0.50, 0.30, "#D9A441", 52)),
    ribbon=("#3CE0B8", "#D9A441"),
    panel_tint="#0A1D15", sidebar_tint="#04100A", border="rgba(120,230,190,0.13)", border_hot="rgba(60,224,184,0.55)",
    text="#E8F2ED", text_dim="#8AA89B", text_faint="#547064",
    accent="#1FB88A", accent_hover="#3CE0B8", accent_press="#15996F", accent_soft="rgba(31,184,138,0.17)",
    action="#D9A441", action_hover="#E8B85A", action_press="#C28F32",
    underline=("#3CE0B8", "#1FB88A", "#D2603A"),
    ok="#1FB88A", warn="#F3C58C", danger="#D2603A",
    field_bg="rgba(210,255,235,0.055)", field_border="rgba(120,230,190,0.15)",
    hover_bg="rgba(150,255,215,0.07)", select_bg="rgba(31,184,138,0.18)",
    menu_bg="#0C2219", scrim="rgba(1,10,6,0.56)",
)

FOREST_GLASS = _theme(
    key="forest", label="Forest", tagline="Moss and bark",
    base="#0F140C", base_top="#1E2916", base_bottom="#080B06",
    glows=((0.12, 0.10, 0.58, "#4E7A33", 205), (0.90, 0.28, 0.50, "#3F5E2E", 190),
           (0.55, 1.00, 0.62, "#7A5528", 160), (0.45, 0.50, 0.30, "#D9A441", 50)),
    ribbon=("#ABD98F", "#D9A441"),
    panel_tint="#161D11", sidebar_tint="#0A0E07", border="rgba(180,220,150,0.12)", border_hot="rgba(150,210,110,0.55)",
    text="#EAF0E1", text_dim="#A0B38E", text_faint="#66775A",
    accent="#86B96D", accent_hover="#ABD98F", accent_press="#6D9F55", accent_soft="rgba(134,185,109,0.17)",
    action="#D9A441", action_hover="#E8B85A", action_press="#C28F32",
    underline=("#ABD98F", "#86B96D", "#D2603A"),
    ok="#86B96D", warn="#F3C58C", danger="#D2603A",
    field_bg="rgba(235,255,215,0.055)", field_border="rgba(180,220,150,0.15)",
    hover_bg="rgba(200,240,170,0.07)", select_bg="rgba(134,185,109,0.2)",
    menu_bg="#1A2214", scrim="rgba(6,9,4,0.56)",
)

VOID_GLASS = _theme(
    key="void", label="Void", tagline="Original dark teal",
    base="#07090C", base_top="#101A1E", base_bottom="#040506",
    glows=((0.12, 0.10, 0.58, "#12665F", 200), (0.90, 0.28, 0.50, "#0E4A47", 190),
           (0.55, 1.00, 0.62, "#7A5220", 140), (0.45, 0.50, 0.30, "#D9A441", 46)),
    ribbon=("#1FB5A8", "#D9A441"),
    panel_tint="#0E1318", sidebar_tint="#05070A", border="rgba(150,230,225,0.11)", border_hot="rgba(31,181,168,0.55)",
    text="#E6ECEF", text_dim="#8A9AA5", text_faint="#56646D",
    accent="#1FB5A8", accent_hover="#3CD3C6", accent_press="#169389", accent_soft="rgba(31,181,168,0.17)",
    action="#D9A441", action_hover="#E8B85A", action_press="#C28F32",
    underline=("#3CD3C6", "#1FB5A8", "#D2603A"),
    ok="#1FB5A8", warn="#F3C58C", danger="#D2603A",
    field_bg="rgba(225,245,250,0.055)", field_border="rgba(150,230,225,0.14)",
    hover_bg="rgba(170,240,235,0.07)", select_bg="rgba(31,181,168,0.18)",
    menu_bg="#121A20", scrim="rgba(2,4,6,0.58)",
)

CONTRAST_GLASS = _theme(
    key="contrast", label="High contrast", tagline="Strong lines, solid panels",
    base="#000000", base_top="#0C0C0C", base_bottom="#000000",
    glows=((0.12, 0.10, 0.5, "#4A3A12", 150), (0.90, 0.28, 0.45, "#0A4A3A", 140),
           (0.55, 1.00, 0.55, "#4A2A08", 130), (0.45, 0.50, 0.30, "#FFD23F", 30)),
    ribbon=("#FFD23F", "#00E5B0"), panel_tint="#0A0A0A", panel_alpha=225, sidebar_tint="#000000", sidebar_alpha=235,
    border="rgba(255,255,255,0.55)", border_hot="rgba(255,255,255,0.95)", highlight=0,
    text="#FFFFFF", text_dim="#D4D4D4", text_faint="#9C9C9C",
    accent="#00E5B0", accent_hover="#5CFFD8", accent_press="#00B88F", accent_soft="rgba(0,229,176,0.20)",
    action="#FFD23F", action_hover="#FFE27A", action_press="#E0B52A", accent_text="#000000", action_text="#000000",
    underline=("#FFE27A", "#FFD23F", "#FF8A63"),
    ok="#00E5B0", warn="#FFDDA6", danger="#FF8A63",
    field_bg="rgba(255,255,255,0.08)", field_border="rgba(255,255,255,0.55)",
    hover_bg="rgba(255,255,255,0.14)", select_bg="rgba(255,255,255,0.22)",
    menu_bg="#0A0A0A", scrim="rgba(0,0,0,0.7)",
)

CHARCOAL_GLASS = _theme(
    key="charcoal", label="Charcoal Glass", tagline="Extra: near-black, green accent, blue/violet streaks",
    doctrine=False,
    base="#0b0d0e", base_top="#15181a", base_bottom="#070808",
    glows=((0.12, 0.10, 0.55, "#23876a", 215), (0.90, 0.25, 0.50, "#3454a8", 190),
           (0.60, 1.00, 0.62, "#6a3a86", 175), (0.45, 0.50, 0.30, "#2fd27a", 60)),
    ribbon=("#2fd27a", "#5b8cff"),
    panel_tint="#14171a", sidebar_tint="#0a0c0d",
    border="rgba(255,255,255,0.085)", border_hot="rgba(255,255,255,0.20)",
    text="#eceff1", text_dim="#a0a9ae", text_faint="#6c767b",
    accent="#2fd27a", accent_hover="#47e08e", accent_press="#22b865", accent_text="#04170c", accent_soft="rgba(47,210,122,0.16)",
    action="#2fd27a", action_hover="#47e08e", action_press="#22b865", action_text="#04170c",
    underline=("#3be39a", "#2fd27a", "#ff6b6b"),
    ok="#2fd27a", warn="#f2b84b", danger="#ff6b6b",
    field_bg="rgba(255,255,255,0.055)", field_border="rgba(255,255,255,0.11)",
    hover_bg="rgba(255,255,255,0.07)", select_bg="rgba(255,255,255,0.10)",
    menu_bg="#16191b", scrim="rgba(0,0,0,0.52)",
)

TEAL_GLASS = _theme(
    key="teal", label="Teal Glass", tagline="Extra: deep teal, glowing edges",
    base="#0b3237", base_top="#0f4147", base_bottom="#072428",
    glows=((0.12, 0.08, 0.60, "#1a9aa6", 200), (0.92, 0.30, 0.50, "#12767c", 190),
           (0.55, 1.00, 0.65, "#0b4a45", 170), (0.45, 0.45, 0.28, "#35e0c0", 55)),
    ribbon=("#35e0c0", "#2fb98f"), texture="diagonal",
    panel_tint="#0a3a40", panel_alpha=128, sidebar_tint="#06272b", sidebar_alpha=170,
    border="rgba(72,214,200,0.24)", border_hot="rgba(94,240,222,0.62)", highlight=50, glow_always=True,
    text="#e6f6f3", text_dim="#93bdb9", text_faint="#5f8c89",
    accent="#35e0b4", accent_hover="#57efc6", accent_press="#27c299", accent_text="#03231c", accent_soft="rgba(53,224,180,0.17)",
    action="#35e0b4", action_hover="#57efc6", action_press="#27c299", action_text="#03231c",
    underline=("#3be39a", "#35e0b4", "#ff7a7a"),
    ok="#35e0b4", warn="#f4c25b", danger="#ff7a7a",
    field_bg="rgba(4,32,36,0.55)", field_border="rgba(72,214,200,0.26)",
    hover_bg="rgba(72,214,200,0.12)", select_bg="rgba(72,214,200,0.20)",
    menu_bg="#0a3036", scrim="rgba(2,18,20,0.58)",
)

JUNGLE = _theme(
    key="jungle", label="Jungle", tagline="Deep forest-green glass",
    base="#003F00", base_top="#00AA00", base_bottom="#002A00",
    glows=((0.12, 0.10, 0.58, "#00C400", 190), (0.90, 0.28, 0.50, "#007A00", 190),
           (0.55, 1.00, 0.62, "#004D00", 170), (0.45, 0.50, 0.30, "#00FF7F", 46)),
    ribbon=("#00FF7F", "#7CFFB8"),
    panel_tint="#001800", panel_alpha=120, sidebar_tint="#001200", sidebar_alpha=150,
    border="rgba(0,255,127,0.30)", border_hot="rgba(0,255,127,0.70)", glow_always=True,
    text="#FFFFFF", text_dim="#D2F2D2", text_faint="#A6D8A6",
    accent="#55FF00", accent_hover="#74FF2E", accent_press="#46D100", accent_text="#062B12",
    accent_soft="rgba(85,255,0,0.20)",
    action="#00FF7F", action_hover="#5CFFAB", action_press="#00D96B", action_text="#062B12",
    underline=("#00FF7F", "#7CFFB8", "#FFD166"),
    ok="#00FF7F", warn="#FFD166", danger="#FF8A63",
    field_bg="rgba(0,20,0,0.50)", field_border="rgba(0,255,127,0.32)",
    hover_bg="rgba(0,255,127,0.12)", select_bg="rgba(0,85,0,0.55)",
    menu_bg="#003300", scrim="rgba(0,16,0,0.60)", accent_fg="#55FF00",
)

TEKTRIBE_EMBER = EMBER          # old name, kept for code that still says it

THEMES: dict[str, Theme] = {t.key: t for t in (EMBER, JUNGLE, EMERALD_GLASS, FOREST_GLASS, VOID_GLASS, CONTRAST_GLASS)}
DEFAULT_THEME = "ember"
LEGACY_THEME_KEYS = {"tektribe": "ember"}     # "TekTribe Ember" is now just "Ember"

FONT_SIZE_MIN, FONT_SIZE_MAX, FONT_SIZE_DEFAULT = 7, 28, 10      # points, same as the other TekTribe tools
UI_SCALE_CHOICES = (100, 125, 150, 175, 200)                      # percent; 0 = Auto
UI_SCALE_MAX = 200

APPEARANCE_FILE = "appearance.json"   # lives in each app's own settings folder

COLOUR_KEYS = ("text", "accent", "bg", "action")
# (key, label, appearance attribute) - same four options and wording as the other tools
COLOUR_ROWS = (("text", "Text colour", "custom_text"), ("accent", "Accent colour", "custom_accent"),
               ("bg", "Background", "custom_bg"), ("action", "Buttons", "custom_action"))


@dataclass
class Appearance:
    theme: str = DEFAULT_THEME
    background: bool = True          # picture behind the glass
    dim: int = 40                    # 0-100, how much the picture is darkened
    font_family: str = ""            # "" = automatic (Segoe UI Variable / Segoe UI on Windows)
    font_size: int = FONT_SIZE_DEFAULT
    ui_scale: int = 0                # 0 = Auto, else 100..200 (percent)
    native_frame: bool = False       # True = ordinary Windows title bar instead of the slim one
    mica: bool = False               # Windows 11 only: let the system Mica material show through (off = painted glass)
    custom_text: str = ""
    custom_accent: str = ""
    custom_bg: str = ""
    custom_action: str = ""
    extra: dict = field(default_factory=dict)

    def overrides(self) -> dict:
        return {"text": self.custom_text, "accent": self.custom_accent, "bg": self.custom_bg, "action": self.custom_action}

    def has_custom_colours(self) -> bool:
        return any(self.overrides().values())

    def reset_colours(self) -> None:
        self.custom_text = self.custom_accent = self.custom_bg = self.custom_action = ""

    @classmethod
    def from_dict(cls, data) -> "Appearance":
        a = cls()
        if not isinstance(data, dict):
            return a
        theme = LEGACY_THEME_KEYS.get(data.get("theme"), data.get("theme"))
        if theme in THEMES:
            a.theme = theme
        if isinstance(data.get("background"), bool):
            a.background = data["background"]
        if isinstance(data.get("dim"), int) and not isinstance(data["dim"], bool):
            a.dim = max(0, min(100, data["dim"]))
        if isinstance(data.get("font_family"), str):
            a.font_family = data["font_family"].strip()
        size = data.get("font_size")
        if isinstance(size, (int, float)) and not isinstance(size, bool):
            a.font_size = int(min(FONT_SIZE_MAX, max(FONT_SIZE_MIN, round(size))))
        scale = data.get("ui_scale")
        if isinstance(scale, (int, float)) and not isinstance(scale, bool):
            a.ui_scale = 0 if scale == 0 else int(min(UI_SCALE_MAX, max(100, round(scale))))
        if isinstance(data.get("native_frame"), bool):
            a.native_frame = data["native_frame"]
        if isinstance(data.get("mica"), bool):
            a.mica = data["mica"]
        for key in ("custom_text", "custom_accent", "custom_bg", "custom_action"):
            setattr(a, key, clean_hex(data.get(key, "")))
        return a

    @classmethod
    def load(cls, path: Path) -> "Appearance":
        """Read appearance.json. A missing or broken file gives the defaults (never raises)."""
        try:
            return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return cls()

    def save(self, path: Path) -> Path:
        """Atomic write: a crash mid-save never leaves a half-written file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".appearance-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({k: v for k, v in asdict(self).items() if k != "extra"}, fh, indent=2)
        os.replace(tmp, path)
        return path

    @property
    def base_px(self) -> int:
        """Pixel size of body text for the chosen point size (96 dpi), before any UI-scale adjustment."""
        return round(self.font_size * 96 / 72)
