"""Windows 10/11 DWM native Acrylic see-through backdrop & titlebar theme sync."""

from __future__ import annotations

import os
import sys


class _Margins:
    """Lazy ctypes MARGINS struct helper."""

    @staticmethod
    def full_sheet():
        import ctypes

        class MARGINS(ctypes.Structure):
            _fields_ = [
                ("cxLeftWidth", ctypes.c_int),
                ("cxRightWidth", ctypes.c_int),
                ("cyTopHeight", ctypes.c_int),
                ("cyBottomHeight", ctypes.c_int),
            ]

        return MARGINS(-1, -1, -1, -1)


def is_win11_acrylic_supported() -> bool:
    """Return True on real Windows 11 (build >= 22621) outside headless offscreen tests."""
    if sys.platform != "win32":
        return False
    if os.environ.get("QT_QPA_PLATFORM", "").lower() in ("offscreen", "minimal"):
        return False
    try:
        ver = sys.getwindowsversion()
        return ver.major >= 10 and ver.build >= 22621
    except Exception:
        return False


def apply_native_window_theme(hwnd: int, dark: bool) -> None:
    """Sync the native Windows 10/11 titlebar to Light or Dark mode cleanly."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        import ctypes

        dwmapi = ctypes.windll.dwmapi
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
            res = dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                ctypes.c_uint(attr),
                ctypes.byref(value),
                ctypes.sizeof(value),
            )
            if res == 0:
                break
    except Exception:
        pass


def apply_native_acrylic_backdrop(hwnd: int, *, enabled: bool, dark: bool) -> bool:
    """Enable or disable real Windows 11 GPU-blurred see-through DWM Acrylic behind the window.

    Returns True if Windows 11 native Acrylic is actively enabled on the window.
    """
    apply_native_window_theme(hwnd, dark=dark)
    if not hwnd or not is_win11_acrylic_supported():
        return False
    try:
        import ctypes

        dwmapi = ctypes.windll.dwmapi
        # Extend DWM glass sheet into the entire client area so Qt translucent pixels reveal Acrylic
        margins = _Margins.full_sheet()
        dwmapi.DwmExtendFrameIntoClientArea(ctypes.c_void_p(hwnd), ctypes.byref(margins))

        # DWMWA_SYSTEMBACKDROP_TYPE = 38:
        #   1 = DWMSBT_NONE (opaque solid)
        #   2 = DWMSBT_MAINWINDOW (Mica - wallpaper blur)
        #   3 = DWMSBT_TRANSIENTWINDOW (Acrylic - live blur of desktop & windows behind!)
        backdrop = ctypes.c_int(3 if enabled else 1)
        res = dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd),
            ctypes.c_uint(38),
            ctypes.byref(backdrop),
            ctypes.sizeof(backdrop),
        )
        return bool(enabled and res == 0)
    except Exception:
        return False
