"""Regression tests for Glass theme preset override clearing and Jungle split-title roles."""
from __future__ import annotations

import json
from dataclasses import asdict

from PySide6.QtWidgets import QApplication

from tekcut.gui.theme.brand import SplitTitle
from tekcut.gui.theme.manager import manager
from tekcut.gui.theme.palette import EMBER, JUNGLE
from tekcut.gui.theme.settings_kit import APPEARANCE, Section, SettingsPanel


def _ensure_app() -> QApplication:
    return QApplication.instance() or QApplication([])


def test_picking_builtin_theme_preset_clears_custom_colour_overrides(tmp_path):
    _ensure_app()
    m = manager()
    old_path = m.path
    old_ap = asdict(m.appearance)
    try:
        ap_file = tmp_path / "appearance.json"
        m.path = ap_file
        m.set_appearance(
            theme="jungle",
            custom_bg="#00AA00",
            custom_accent="#005500",
            custom_text="#FFFFFF",
            custom_action="#00FF7F",
        )
        assert m.appearance.custom_bg == "#00AA00"
        assert m.appearance.custom_accent == "#005500"

        panel = SettingsPanel([Section(APPEARANCE, "Appearance", "palette")], lambda **kw: m.set_appearance(**kw))
        panel._pick_theme("ember")

        assert m.appearance.theme == "ember"
        assert m.appearance.custom_text == ""
        assert m.appearance.custom_accent == ""
        assert m.appearance.custom_bg == ""
        assert m.appearance.custom_action == ""
        assert m.theme.base.lower() == EMBER.base.lower()
        assert m.theme.accent.lower() == EMBER.accent.lower()

        saved = json.loads(ap_file.read_text(encoding="utf-8"))
        assert saved["theme"] == "ember"
        assert saved["custom_bg"] == ""
        assert saved["custom_accent"] == ""
        assert saved["custom_text"] == ""
        assert saved["custom_action"] == ""
        panel.close()
    finally:
        m.path = old_path
        m.set_appearance(**old_ap)


def test_jungle_split_title_uses_spring_green_and_white(tmp_path):
    _ensure_app()
    m = manager()
    old_path = m.path
    old_ap = asdict(m.appearance)
    try:
        m.path = tmp_path / "appearance.json"
        m.set_appearance(
            theme="jungle",
            custom_text="",
            custom_accent="",
            custom_bg="",
            custom_action="",
        )
        from tekcut.gui.window import TITLE_ROLES
        assert TITLE_ROLES["jungle"] == ("action", "text")
        st = SplitTitle("Tek", "Cut", first_role="action", second_role="text")
        html = st.text().lower()
        assert JUNGLE.action.lower() in html
        assert JUNGLE.text.lower() in html
    finally:
        m.path = old_path
        m.set_appearance(**old_ap)
