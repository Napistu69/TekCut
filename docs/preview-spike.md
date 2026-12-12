# Preview spike: how the player draws video

Question: use Qt's ready-made video widget (QVideoWidget), or draw the frames ourselves?

## What we tried

1. **QVideoWidget.** Plays fine, but on Windows it draws through its own native surface. Anything painted on top
   (the crop guide, the blurred-background or bars preview, the glass edges) either flickers or is hidden, and it
   ignores our rounded glass frame. Screenshots of it in tests come out black.
2. **QGraphicsVideoItem.** Overlays work, but it drags in the Graphics View system and is slow on 4K at 150% scaling.
3. **QVideoSink + our own painter (chosen).** QMediaPlayer hands each frame to a QVideoSink; we turn it into an
   image and paint it in `VideoView`. One paint pass draws the frame, the shape preview and the guides.

## Why option 3

- The preview shows the real result: Fill shades the part that gets cropped, Blurred background and Bars show the
  real framing.
- Works the same in the offscreen test mode, so the GUI tests and screenshots are real.
- Sharp at any Windows scaling, because we scale once to device pixels.

## Limits we accepted

- Qt Multimedia can't play backwards, so **J** jumps back one second instead of reverse playback. **L** speeds
  up forward play (1x, 2x, 4x), **K** pauses.
- Frame stepping (Left/Right arrow) seeks by one frame time; on long-GOP files it can take a moment.
- Export never uses the preview; ffmpeg reads the original file, so preview speed never affects quality.
