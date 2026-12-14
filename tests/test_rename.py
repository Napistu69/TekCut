"""The TekStudio -> TekCut rename: settings carry-over, old project files, the installer's upgrade promise, and a
guard that the old name only lives where it is meant to."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tekcut import APP_NAME, APP_VERSION
from tekcut.core import paths
from tekcut.core.project import LEGACY_FORMAT, Project, ProjectError

ROOT = Path(__file__).resolve().parents[1]
OLD_APP_ID = "{{6F3B2C1E-7A0D-4E8B-9C35-5E1D7A9B4F21}"      # TekStudio 0.1.0's installer AppId; must never change


def fill(folder: Path, theme="jungle") -> Path:
    folder.mkdir(parents=True)
    (folder / "settings.json").write_text(json.dumps({"volume": 33, "last_dir": "D:/Clips"}), encoding="utf-8")
    (folder / "appearance.json").write_text(json.dumps({"theme": theme}), encoding="utf-8")
    (folder / "logs").mkdir()
    (folder / "logs" / "exports.log").write_text("old export\n", encoding="utf-8")
    return folder


def snapshot(folder: Path) -> dict[str, str]:
    return {str(p.relative_to(folder)): p.read_text(encoding="utf-8") for p in sorted(folder.rglob("*")) if p.is_file()}


# ---------------------------------------------------------------- settings carry-over
def test_old_folder_present_new_absent_copies_everything_and_leaves_old_alone(tmp_path):
    old, new = fill(tmp_path / "TekStudio"), tmp_path / "TekCut"
    before = snapshot(old)
    assert paths.migrate_legacy_config(new, old) is True
    assert snapshot(new) == before
    assert snapshot(old) == before                     # the old folder is untouched (copied, never moved)
    assert not [p for p in tmp_path.iterdir() if "migrating" in p.name]


def test_both_present_keeps_the_new_one_and_does_not_merge(tmp_path):
    old = fill(tmp_path / "TekStudio", theme="jungle")
    new = fill(tmp_path / "TekCut", theme="ember")
    (old / "only-in-old.txt").write_text("x", encoding="utf-8")
    new_before, old_before = snapshot(new), snapshot(old)
    assert paths.migrate_legacy_config(new, old) is False
    assert snapshot(new) == new_before and snapshot(old) == old_before


def test_neither_present_does_nothing(tmp_path):
    new = tmp_path / "TekCut"
    assert paths.migrate_legacy_config(new, tmp_path / "TekStudio") is False
    assert not new.exists()


def test_a_failed_copy_leaves_no_half_folder_so_it_can_retry(tmp_path, monkeypatch):
    old, new = fill(tmp_path / "TekStudio"), tmp_path / "TekCut"

    def boom(src, dst, *a, **k):
        Path(dst).mkdir()
        (Path(dst) / "half.txt").write_text("partial", encoding="utf-8")
        raise OSError("disk full")

    monkeypatch.setattr(shutil, "copytree", boom)
    assert paths.migrate_legacy_config(new, old) is False
    assert not new.exists() and [p.name for p in tmp_path.iterdir()] == ["TekStudio"]
    monkeypatch.undo()
    assert paths.migrate_legacy_config(new, old) is True            # next start works


def test_a_plain_file_called_tekstudio_is_not_a_settings_folder(tmp_path):
    (tmp_path / "TekStudio").write_text("not a folder", encoding="utf-8")
    assert paths.migrate_legacy_config(tmp_path / "TekCut", tmp_path / "TekStudio") is False


@pytest.mark.parametrize("platform,folder", [("win32", "TekCut"), ("linux", "tekcut")])
def test_config_dir_migrates_on_first_start_and_not_again(tmp_path, monkeypatch, platform, folder):
    monkeypatch.delenv("TEKCUT_CONFIG_DIR")
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    old = fill(tmp_path / ("TekStudio" if platform == "win32" else "tekstudio"))
    got = paths.config_dir()
    assert got == tmp_path / folder
    assert (got / "settings.json").read_text(encoding="utf-8") == (old / "settings.json").read_text(encoding="utf-8")
    from tekcut.settings import Settings
    s = Settings.load()
    assert s.volume == 33 and s.last_dir == "D:/Clips"                 # TekCut really reads the carried-over settings
    (got / "settings.json").write_text(json.dumps({"volume": 5}), encoding="utf-8")
    assert paths.config_dir() == got and json.loads((got / "settings.json").read_text())["volume"] == 5


def test_config_dir_with_nothing_old_just_makes_an_empty_folder(tmp_path, monkeypatch):
    monkeypatch.delenv("TEKCUT_CONFIG_DIR")
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    got = paths.config_dir()
    assert got == tmp_path / "tekcut" and got.is_dir() and not any(got.iterdir())


def test_explicit_config_dir_override_is_never_migrated(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "x"))
    fill(tmp_path / "x" / "tekstudio")
    monkeypatch.setenv("TEKCUT_CONFIG_DIR", str(tmp_path / "portable"))
    assert not any(paths.config_dir().iterdir())


# ---------------------------------------------------------------- old project files
def test_old_tekstudio_project_still_opens_and_saves_as_tekcut(tmp_path):
    old = tmp_path / "talk.tekstudio"
    old.write_text(json.dumps({"format": LEGACY_FORMAT, "version": 1, "app": "TekStudio 0.1.0",
                               "sources": [{"id": "s1", "path": "a.mp4", "abs_path": "/v/a.mp4"}],
                               "segments": [{"id": "g1", "source": "s1", "start_s": 1.0, "end_s": 4.0}]}),
                   encoding="utf-8")
    p = Project.load(old)
    assert [(g.start_s, g.end_s) for g in p.segments] == [(1.0, 4.0)]
    out = p.save(old)
    assert out.suffix == ".tekcut" and old.exists()                    # the old file is left alone
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["format"] == "tekcut-project" and data["app"] == f"{APP_NAME} {APP_VERSION}"
    assert Project.load(out).segments[0].end_s == 4.0


def test_unknown_format_is_still_refused(tmp_path):
    with pytest.raises(ProjectError):
        Project.from_dict({"format": "something-else", "version": 1})


# ---------------------------------------------------------------- installer promise and release names
ISS = (ROOT / "installer" / "TekCut.iss").read_text(encoding="utf-8")
CI = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def test_installer_keeps_the_old_app_id_so_windows_upgrades_in_place():
    assert f"AppId={OLD_APP_ID}" in ISS
    assert "UsePreviousAppDir=yes" in ISS                                # an upgrade lands in the folder it was in


def test_installer_removes_the_old_program_and_shortcuts_and_makes_new_ones():
    for gone in ('{app}\\TekStudio.exe', '{app}\\tekstudio-cli.exe', '{autoprograms}\\TekStudio\\TekStudio.lnk',
                 '{autoprograms}\\TekStudio\\Uninstall TekStudio.lnk', '{autodesktop}\\TekStudio.lnk'):
        assert re.search(r'^Type: files; Name: "' + re.escape(gone) + '"', ISS, re.M), gone
    assert 'Type: dirifempty; Name: "{autoprograms}\\TekStudio"' in ISS
    assert 'Name: "{group}\\TekCut"; Filename: "{app}\\TekCut.exe"' in ISS
    assert 'Name: "{autodesktop}\\TekCut"; Filename: "{app}\\TekCut.exe"' in ISS
    assert 'Name: "{group}\\Uninstall TekCut"' in ISS


def test_installer_never_deletes_settings_or_user_files():
    deletes = re.findall(r'^Type: \w+; Name: "([^"]+)"', ISS, re.M)
    assert deletes and all(d.startswith(("{app}", "{autoprograms}", "{autodesktop}")) for d in deletes)
    assert not any("appdata" in d.lower() for d in deletes)


def test_release_file_names_match_between_installer_and_ci():
    assert "OutputBaseFilename=TekCut-{#AppVersion}-win64-setup" in ISS
    assert 'TekCut-$v-win64-setup.exe' in CI and 'TekCut-$v-win64-portable.zip' in CI
    assert "release\\SHA256SUMS.txt" in CI


def test_version_is_the_same_everywhere():
    assert re.search(r'^version = "' + re.escape(APP_VERSION) + '"', (ROOT / "pyproject.toml").read_text(), re.M)
    assert f'#define AppVersion "{APP_VERSION}"' in ISS
    assert (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split("## ")[1].startswith(APP_VERSION)


def test_github_links_point_at_tekcut():
    from tekcut import URL_GITHUB, URL_OVERSEER
    assert URL_GITHUB == "https://github.com/Napistu69/TekCut" and URL_OVERSEER == "https://overseer.ae"
    assert "https://github.com/Napistu69/TekCut" in (ROOT / "README.md").read_text(encoding="utf-8")


# ---------------------------------------------------------------- the old name stays where it is meant to
ALLOWED_OLD_NAME = {"CHANGELOG.md", "README.md", "src/tekcut/core/paths.py", "src/tekcut/core/project.py",
                    "installer/TekCut.iss", "tests/test_rename.py"}


def test_old_name_only_appears_where_it_is_meant_to():
    try:
        files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    offenders = []
    for f in files:
        if f in ALLOWED_OLD_NAME or not (ROOT / f).is_file():
            continue
        try:
            text = (ROOT / f).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if re.search("tekstudio", text, re.I) or re.search("tekstudio", f, re.I):
            offenders.append(f)
    assert not offenders, offenders
