# TekCut

**The Tek, for the Tribe.** A free, offline video cutter for Windows. Open a video, cut out what you don't want,
pick a shape for X, Shorts or Reels, and save. No account, no watermark, nothing sent anywhere.

Version 0.2.2 "Quick Cut". MIT licence.

TekCut was called TekStudio up to v0.1.0.

![TekCut](assets/icon.png)

| Cutting a clip (Ember) | The same, in Jungle |
|---|---|
| ![TekCut editor with a clip split into three parts, the middle part turned off](docs/shots/editor.png) | ![TekCut editor in the Jungle theme](docs/shots/editor-jungle.png) |

![TekCut Settings, Appearance page](docs/shots/settings.png)

*Screenshots of the real app (0.2.1), captured on a Linux test machine with a generated test clip.*

## What it does

- **Cut and trim.** Mark where a part starts (I) and ends (O), split at the playhead (S), turn parts off, move them
  up or down. Undo and redo everything.
- **Lossless when it can.** If you only cut, TekCut copies the video straight from the original, with no quality
  loss and in seconds. A green **Lossless Stream Copy** badge shows when that happens. If something forces a
  re-encode (a new shape, a preset, files that don't match), an amber **Re-encode** badge tells you why in plain words.
- **Shapes for social media.** Source, 16:9, 9:16, 1:1 and 4:5. Fit it by cropping (**Fill**), with a **Blurred
  background**, or with **Bars**. The preview shows exactly what you'll get.
- **Presets.** Lossless copy, X 1080p, Shorts/Reels 1080x1920, Square 1080, Small share, Audio only.
- **Fast.** Uses your graphics card's encoder when it works (NVIDIA, Intel, AMD), tested once at start-up, or a
  built-in one if not.
- **Safe.** It never overwrites your original. A cancelled export leaves no half-made file. Every export is written
  to a log (Settings, then FFmpeg & encoders, then Open log).
- **Yours.** Themes (Ember, Jungle and more), font and size, custom colours. Sharp on 4K screens.

## Install (Windows 10 or 11)

Pick one:

- **Installer:** run `TekCut-0.2.2-win64-setup.exe`. It adds Start-menu (and, if you like, desktop) shortcuts.
  Later versions install over it in place, and your shortcuts and settings stay.
- **Portable:** unzip `TekCut-0.2.2-win64-portable.zip` anywhere and run `TekCut.exe`.

Both include everything, FFmpeg too. You can check the download against `SHA256SUMS.txt`.

### Already have TekStudio 0.1.0?

Run the TekCut installer. It updates your TekStudio in place: one program, one Start-menu entry, and the old
TekStudio shortcuts are replaced by TekCut ones (no duplicates). The first time TekCut starts it **copies** your
TekStudio settings (look, colours, last folder, export log) into its own settings folder. Your old TekStudio
settings folder is left exactly as it was. Projects you saved as `.tekstudio` still open; saving makes a
new `.tekcut` file next to them.

## Use

1. **Open** a video (Ctrl+O, or drag it onto the window).
2. Play it and **split** where you want to cut (S), or mark **in** (I) and **out** (O).
3. Switch off the parts you don't want. Change the order with the arrows.
4. Pick a **shape** and **preset** on the right if you're posting it somewhere.
5. **Export** (Ctrl+E). Save the project (Ctrl+S) to come back to it later.

### Keyboard shortcuts

| Key | What it does |
| --- | --- |
| Space | Play / pause |
| K | Pause |
| L | Play forward; press again for 2x, 4x |
| J | Jump back 1 second |
| Left / Right | One frame back / forward |
| I / O | Mark in / mark out |
| S | Split at the playhead |
| Delete | Remove the selected part |
| Ctrl+Z / Ctrl+Y | Undo / redo |
| Ctrl+O / Ctrl+S / Ctrl+E | Open / save project / export |

### Command line

`tekcut-cli.exe` does the same work without the window:

    tekcut-cli cut input.mp4 --start 12 --end 40 -o clip.mp4
    tekcut-cli export project.tekcut -o out.mp4 --preset shorts-reels-1080x1920
    tekcut-cli presets
    TekCut.exe --diagnose report.json

## Privacy

TekCut works 100% offline. No telemetry. The only time it goes online is when you click **Check for updates**
(off at start-up unless you switch it on), and then it only asks GitHub for the latest version number.

## For developers

    python -m venv .venv && .venv\Scripts\activate
    pip install -r requirements-build.txt && pip install -e .
    python tools/fetch_ffmpeg.py            # pinned LGPL ffmpeg into vendor/
    python -m pytest
    pyinstaller tekcut.spec --noconfirm  # dist\TekCut\
    iscc /DAppVersion=0.2.2 installer\TekCut.iss

GitHub Actions (`.github/workflows/ci.yml`) tests on Windows, Linux and macOS and builds the installer, the
portable zip and the checksum file.

## Licence

MIT, see [LICENSE](LICENSE). FFmpeg (LGPL) and Qt/PySide6 (LGPL) are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Made by TekTribe. [GitHub](https://github.com/Napistu69/TekCut) · [overseer.ae](https://overseer.ae)
