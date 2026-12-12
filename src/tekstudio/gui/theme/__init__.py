"""TekTribe glass kit: colours, style sheet, procedural backdrop, icons, widgets, the GlassShell window and the
settings overlay with its Appearance page. App-agnostic: nothing here imports the app that uses it.
See docs/GLASS_KIT.md."""
from .custom import build_theme, contrast_issues
from .manager import ThemeManager, css_color, install, manager, set_manager
from .palette import (APPEARANCE_FILE, CHARCOAL_GLASS, COLOUR_ROWS, DEFAULT_THEME, EMBER, JUNGLE, TEAL_GLASS,
                      TEKTRIBE_EMBER, THEMES, Appearance, Theme)

__all__ = ["APPEARANCE_FILE", "Appearance", "CHARCOAL_GLASS", "COLOUR_ROWS", "DEFAULT_THEME", "EMBER", "JUNGLE",
           "TEAL_GLASS", "TEKTRIBE_EMBER",
           "THEMES", "Theme", "ThemeManager", "build_theme", "contrast_issues", "css_color", "install", "manager",
           "set_manager"]
