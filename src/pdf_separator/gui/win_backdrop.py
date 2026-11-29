"""Windows 10/11 DWM native titlebar theme synchronization (safe no-op on other OSes)."""

from __future__ import annotations

import sys


def apply_native_window_theme(hwnd: int, dark: bool) -> None:
    """Sync the native Windows 10/11 titlebar to Light or Dark mode cleanly."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        import ctypes

        dwmapi = ctypes.windll.dwmapi
        value = ctypes.c_int(1 if dark else 0)
        # DWMWA_USE_IMMERSIVE_DARK_MODE (20 on Win10 20H1+ / Win11, 19 on earlier builds)
        for attr in (20, 19):
            res = dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                ctypes.c_uint(attr),
                ctypes.byref(value),
                ctypes.sizeof(value),
            )
            if res == 0:
                break
    except Exception:
        # Headless/offscreen or older platform; fail silently.
        pass
