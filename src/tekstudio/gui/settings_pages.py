"""TekStudio's own settings sections (Appearance comes from the glass kit). Changes save at once."""
from __future__ import annotations

from ..core.presets import PRESETS
from .editor import bar_button
from .parts import fit_combo, flow_box
from .theme.layout import px
from .theme.settings_kit import APPEARANCE, Section, SettingRow, section
from .theme.widgets import ToggleSwitch, label


def _switch(on: bool, name: str, cb):
    t = ToggleSwitch(on)
    t.setAccessibleName(name)
    t.toggled.connect(cb)
    return t


def sections(win) -> list[Section]:
    s = win.settings

    def editing():
        keys = list(PRESETS)
        c = fit_combo([PRESETS[k].label for k in keys], keys.index(s.default_preset) if s.default_preset in keys else 0,
                      "Default preset")
        c.currentIndexChanged.connect(lambda i: win.update_setting(default_preset=keys[i]))
        return section("Editing", [
            SettingRow("Snap to keyframe", "New projects start with cuts snapping to the nearest keyframe, so a "
                       "lossless copy starts exactly where you marked.",
                       _switch(s.snap_to_keyframes, "Snap to keyframe",
                               lambda on: win.update_setting(snap_to_keyframes=on))),
            SettingRow("Default export preset", "Used when you open a new video.", c),
        ], intro="Your originals are only read. Exports never replace a source file.")

    def ffmpeg_section():
        win.w_caps = label(win.caps_text(), "caption", wrap=True)
        btns, f = flow_box(px(8))
        f.addWidget(bar_button("Test again", "retry", None, lambda: win.start_caps_probe(force=True)))
        f.addWidget(bar_button("View export log", "log", None, win.open_log))
        return section("FFmpeg & encoders", [
            SettingRow("ffmpeg in use", "TekStudio ships an LGPL ffmpeg and runs it as a separate program. It may "
                       "only open files on this PC.", None), win.w_caps,
            SettingRow("Graphics card test", "At start-up every GPU encoder (NVIDIA NVENC, Intel Quick Sync, AMD AMF) "
                       "gets a one-frame test. Only the ones that really work are used; otherwise the CPU takes over.",
                       btns),
        ])

    def updates_section():
        win.w_update_status = label(win.update_status, "caption", wrap=True)
        return section("Updates", [
            SettingRow("Check for updates when TekStudio starts", "Off unless you switch it on. One question to "
                       "GitHub; nothing about you or your files is sent.",
                       _switch(s.check_updates_on_start, "Check at start",
                               lambda on: win.update_setting(check_updates_on_start=on))),
            SettingRow("Check now", "", bar_button("Check for updates", "retry", None,
                                                    lambda: win.check_updates(manual=True))),
            win.w_update_status,
        ])

    return [Section("editing", "Editing", "cut", editing),
            Section("ffmpeg", "FFmpeg & encoders", "film", ffmpeg_section),
            Section(APPEARANCE, "Appearance", "palette"),
            Section("updates", "Updates", "retry", updates_section)]
