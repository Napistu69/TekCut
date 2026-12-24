# Changelog

TekCut uses semantic version numbers: MAJOR.MINOR.PATCH.

## 0.2.3 (2026-12-24)
- Settings → Appearance: clicking a built-in theme preset now clears saved custom colour overrides so the chosen theme takes effect immediately.
- Added a NOTICE file documenting PySide6/shiboken6 (LGPL-3.0) and LGPL FFmpeg.
- CI: dropped the cancelled macOS job and upgraded GitHub Actions workflow steps off deprecated Node.js 20 majors.

## 0.2.2 (2026-12-17)

- README now shows real screenshots of the app (the editor in Ember and in Jungle, and Settings). The portable zip carries the new README. The program itself works the same as 0.2.1.

## 0.2.1 (2026-12-15)

- Jungle theme accent changed to #55FF00 (was #005500); other Jungle colours unchanged.

## 0.2.0 (2026-12-14)

TekStudio is now **TekCut**. Same program, new name: nothing else about how it cuts has changed.

- Renamed everywhere you can see it: the window title, About, Settings, the program (`TekCut.exe`, `tekcut-cli.exe`),
  the Start-menu and desktop shortcuts, the installer, the portable zip and the GitHub page
  (https://github.com/Napistu69/TekCut). The old GitHub address forwards to the new one.
- In-place upgrade: the installer is the same program to Windows as TekStudio's, so it updates an existing install
  instead of adding a second one. The old TekStudio shortcuts are removed and TekCut ones take their place.
- Settings carry over: on first start, if TekCut has no settings folder yet and a TekStudio one exists
  (for example `%APPDATA%\TekStudio`), it is copied across. The old folder is never changed or deleted.
- Projects now save as `.tekcut`. Old `.tekstudio` projects still open, and saving one writes a new `.tekcut` file.
- Release files are now named `TekCut-<version>-win64-setup.exe`, `TekCut-<version>-win64-portable.zip` and `SHA256SUMS.txt`.

## 0.1.0 (2026-12-12) (as TekStudio)

First release: Quick Cut.

- Open a video, play it, step frame by frame, mark in/out, split, and cut out the parts you don't want.
- Turn any part off, or move parts up and down, before you save. Undo and redo for every edit.
- Lossless Stream Copy: when nothing needs changing, the cut is copied straight from the original, with no quality loss and in seconds. A green badge says so; an amber "Re-encode" badge says why it can't be lossless, in plain words.
- Snap to keyframes (on by default), so lossless cuts land cleanly.
- Shapes: Source, 16:9, 9:16, 1:1, 4:5, with three ways to fit: Fill (crop), Blurred background, or Bars. The preview shows the real result.
- Presets: Lossless copy, X 1080p, Shorts/Reels 1080x1920, Square 1080, Small share, Audio only.
- Uses the fastest working encoder on your PC (NVIDIA, Intel, AMD or a built-in one). Each one is test-run once at start-up.
- Export never overwrites your original. A cancelled or failed export leaves no half-made file. Every export is logged.
- Projects save as `.tekstudio` files.
- Settings (font, size, colour themes Ember and Jungle and more, custom colours), About, and an update check that only runs when you click it.
- Sharp on 4K screens at any Windows scaling.
- 100% offline. No accounts, no tracking, no watermark.

Known limit: a lossless join of videos that store frames out of order (most phone and x264 footage) can keep up to
about 2 extra frames at each join. Pick any other preset when a join must be frame-exact.
