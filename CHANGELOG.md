# Changelog

TekStudio uses semantic version numbers: MAJOR.MINOR.PATCH.

## 0.1.0 (2026-12-12)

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
