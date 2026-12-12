# Third-party notices

TekStudio itself is MIT licensed (see LICENSE). It ships with, or runs, these open-source parts.
None of them is GPL, AGPL or SSPL.

## FFmpeg (LGPL v3 or later)

TekStudio runs `ffmpeg` and `ffprobe` as separate programs. The Windows installer and portable zip include the
BtbN "win64-lgpl-shared" build of FFmpeg n9.1 (`ffmpeg-n9.1-12-g79619c55e3-win64-lgpl-shared-9.1.zip`,
SHA-256 `0a815b30835695c08bdcc280ae288378d636f3d42f1421521ce74df3ce9e0a4c`), from the dated release
https://github.com/BtbN/FFmpeg-Builds/releases/tag/autobuild-2026-12-07-13-42.

- It is configured without `--enable-gpl` and without `--enable-nonfree`, so it contains no x264, x265 or other
  GPL parts. H.264 is encoded with the hardware encoders in your graphics card, or with OpenH264 (BSD).
- The FFmpeg DLLs sit as plain files in the `_internal\ffmpeg\bin` folder. You may replace them with your own
  build of the same version.
- FFmpeg source code: https://ffmpeg.org/download.html and
  https://github.com/FFmpeg/FFmpeg/commit/79619c55e3. Build scripts:
  https://github.com/BtbN/FFmpeg-Builds/tree/autobuild-2026-12-07-13-42.
- The full LGPL licence text ships next to it as `ffmpeg\LICENSE.txt`, and where it came from is in `ffmpeg\SOURCE.txt`.

FFmpeg is a trademark of Fabrice Bellard, originator of the FFmpeg project.

## Qt for Python (PySide6) and Qt 6.12 (LGPL v3)

The window, the preview player (Qt Multimedia) and the icons (Qt SVG) use PySide6 6.12.1 and the Qt 6.12
libraries, under the GNU Lesser General Public License v3. They are used unmodified and loaded as separate DLLs
in the one-folder build, so you can swap them for your own build. Source: https://code.qt.io/ and
https://download.qt.io/official_releases/QtForPython/.

Qt modules that are GPL-only (Qt Charts, Data Visualization, Graphs, Virtual Keyboard, Quick 3D, Qt 3D,
CoAP, MQTT, OPC UA) are not used and are left out of every build.

Qt Multimedia plays the preview with its own LGPL FFmpeg libraries, which come inside the PySide6 wheel
unchanged. It also needs the Qt Network library to load; TekStudio never uses it to go online.

## Python (PSF licence)

The builds include the Python 3 runtime, under the Python Software Foundation License.
https://docs.python.org/3/license.html

## PyInstaller bootloader (GPL v2 with a special exception)

The small launcher that starts `TekStudio.exe` comes from PyInstaller. Its licence has an exception that lets it be
used with programs under any licence, so it does not make TekStudio GPL. https://pyinstaller.org/en/stable/license.html

## Inno Setup (installer only)

The Windows installer is made with Inno Setup (free, open source, own permissive licence). https://jrsoftware.org/isinfo.php
