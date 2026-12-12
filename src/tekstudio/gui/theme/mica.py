"""Optional Windows 11 Mica backdrop. Off by default; the painted glass is the standard look.

Mica is a Windows 11 system material (build 22000+). On anything else, or if the call fails, supported() is
False / apply() returns False and the window keeps the painted glass. Pure ctypes, no extra dependency."""
from __future__ import annotations

import sys

WIN11_BUILD = 22000
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMSBT_NONE, DWMSBT_MAINWINDOW = 1, 2
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_BORDER_COLOR = 34
DWMWA_COLOR_NONE = 0xFFFFFFFE
DWMWCP_DONOTROUND = 1


def frameless_fix(hwnd: int, dwm=None) -> dict:
    """Frameless glass window on Windows: no system accent border and no system corner clipping (we paint our own
    rounded glass). Windows 10 does not know these attributes; the calls then just fail and nothing changes.
    Returns {attribute: HRESULT} so tests can check what was asked. dwm is injectable for tests."""
    out = {}
    if dwm is None:
        if sys.platform != "win32" or not hwnd:
            return out
        try:
            import ctypes
            dwm = ctypes.windll.dwmapi
        except Exception:  # noqa: BLE001
            return out
    import ctypes
    from ctypes import wintypes
    h = wintypes.HWND(int(hwnd))
    for attr, value in ((DWMWA_BORDER_COLOR, ctypes.c_uint(DWMWA_COLOR_NONE)),
                        (DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.c_int(DWMWCP_DONOTROUND))):
        try:
            out[attr] = int(dwm.DwmSetWindowAttribute(h, attr, ctypes.byref(value), ctypes.sizeof(value)))
        except Exception:  # noqa: BLE001
            out[attr] = -1
    return out


def windows_build() -> int:
    if sys.platform != "win32":
        return 0
    try:
        return int(sys.getwindowsversion().build)
    except (AttributeError, ValueError):
        return 0


def supported(build: int | None = None) -> bool:
    return (windows_build() if build is None else build) >= WIN11_BUILD


def apply(hwnd: int, on: bool = True) -> bool:
    """Ask Windows to draw Mica behind the window. Returns True only if Windows accepted it."""
    if not supported() or not hwnd:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        dwm = ctypes.windll.dwmapi

        class MARGINS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_int), ("r", ctypes.c_int), ("t", ctypes.c_int), ("b", ctypes.c_int)]

        h = wintypes.HWND(int(hwnd))
        dark = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(h, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(dark), ctypes.sizeof(dark))
        m = MARGINS(-1, -1, -1, -1) if on else MARGINS(0, 0, 0, 0)
        dwm.DwmExtendFrameIntoClientArea(h, ctypes.byref(m))
        kind = ctypes.c_int(DWMSBT_MAINWINDOW if on else DWMSBT_NONE)
        hr = dwm.DwmSetWindowAttribute(h, DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(kind), ctypes.sizeof(kind))
        return hr == 0
    except Exception:  # noqa: BLE001 - any failure means: keep the painted glass
        return False
