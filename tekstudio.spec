# PyInstaller spec for TekStudio: a ONE-FOLDER build (never one-file), so the LGPL Qt (PySide6) libraries and the
# LGPL FFmpeg stay ordinary, user-replaceable files:
#   dist\TekStudio\TekStudio.exe       the window (also --diagnose / --smoke-screenshot)
#   dist\TekStudio\tekstudio-cli.exe   the command-line tool (console)
#   dist\TekStudio\_internal\ffmpeg\   the pinned BtbN LGPL ffmpeg (from tools/fetch_ffmpeg.py)
#
#   pyinstaller tekstudio.spec --noconfirm
import os
import sys

here = os.path.abspath(SPECPATH)
sys.path.insert(0, os.path.join(here, "tools"))
import version_info as _vi  # noqa: E402

os.makedirs(workpath, exist_ok=True)
gui_version = os.path.join(workpath, "version_gui.txt")
cli_version = os.path.join(workpath, "version_cli.txt")
with open(gui_version, "w", encoding="utf-8") as fh:
    fh.write(_vi.render("TekStudio.exe"))
with open(cli_version, "w", encoding="utf-8") as fh:
    fh.write(_vi.render("tekstudio-cli.exe", "TekStudio command-line tool"))

# GPL-only (or commercial-only) Qt modules shipped in PySide6-Addons. They are never imported and must never be
# bundled: QtCharts, QtDataVisualization, QtGraphs, QtVirtualKeyboard, QtQuick3D, Qt3D*, QtCoap, QtMqtt, QtOpcUa.
GPL_QT = ["QtCharts", "QtDataVisualization", "QtGraphs", "QtGraphsWidgets", "QtVirtualKeyboard", "QtQuick3D",
          "Qt3DCore", "Qt3DRender", "Qt3DInput", "Qt3DLogic", "Qt3DAnimation", "Qt3DExtras", "QtCoap", "QtMqtt",
          "QtOpcUa"]
UNUSED_QT = ["QtQml", "QtQuick", "QtQuickWidgets", "QtWebEngineCore", "QtWebEngineWidgets", "QtPdf",
             "QtBluetooth", "QtPositioning", "QtSensors", "QtSerialPort", "QtWebSockets", "QtDesigner", "QtSql",
             "QtTest", "QtHelp"]
EXCLUDES = ([f"PySide6.{m}" for m in GPL_QT + UNUSED_QT] +
            ["tkinter", "_tkinter", "numpy", "pytest", "unittest", "pydoc", "lib2to3", "setuptools", "pkg_resources"])
GPL_FILE_MARKERS = tuple(m.lower() for m in ["Qt6Charts", "Qt6DataVisualization", "Qt6Graphs", "Qt6VirtualKeyboard",
                                             "Qt6Quick3D", "Qt63D", "Qt6Coap", "Qt6Mqtt", "Qt6OpcUa", "qtvirtualkeyboard",
                                             "QtCharts", "QtDataVisualization", "QtGraphs", "QtQuick3D", "Qt3D"])
# Qt6Network stays: Qt Multimedia (the preview player) links against it. TekStudio never imports QtNetwork.
DROP_FILES = {"opengl32sw.dll", "qtuiotouchplugin.dll"}


def keep(entry) -> bool:
    name = os.path.basename(entry[0]).lower()
    return name not in DROP_FILES and not any(m in name for m in GPL_FILE_MARKERS)


datas = [(os.path.join(here, "assets", "icon.png"), "assets"), (os.path.join(here, "assets", "icon.ico"), "assets"),
         (os.path.join(here, "src", "tekstudio", "core", "presets"), os.path.join("tekstudio", "core", "presets")),
         (os.path.join(here, "LICENSE"), "."), (os.path.join(here, "THIRD_PARTY_NOTICES.md"), ".")]
vendor_ffmpeg = os.path.join(here, "vendor", "ffmpeg")
if os.path.isdir(vendor_ffmpeg):
    datas.append((vendor_ffmpeg, "ffmpeg"))

a = Analysis([os.path.join(here, "app.py")], pathex=[os.path.join(here, "src")], datas=datas, excludes=EXCLUDES,
             hiddenimports=["PySide6.QtMultimedia", "PySide6.QtSvg"], noarchive=False)
a.binaries = [b for b in a.binaries if keep(b)]
a.datas = [d for d in a.datas if keep(d)]
pyz = PYZ(a.pure)
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name="TekStudio", console=False, upx=False,
          icon=os.path.join(here, "assets", "icon.ico"), version=gui_version)
cli = EXE(pyz, a.scripts, [], exclude_binaries=True, name="tekstudio-cli", console=True, upx=False,
          icon=os.path.join(here, "assets", "icon.ico"), version=cli_version)
coll = COLLECT(gui, cli, a.binaries, a.datas, name="TekStudio", strip=False, upx=False)
