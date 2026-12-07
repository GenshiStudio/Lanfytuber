from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

from PySide6.QtWidgets import QWidget


# DWM attributes documented by Microsoft for standard Win32 title bars.
_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_BORDER_COLOR = 34
_DWMWA_CAPTION_COLOR = 35
_DWMWA_TEXT_COLOR = 36

_BLACK = 0x00000000
_WHITE = 0x00FFFFFF


def _set_dwm_attribute(hwnd: int, attribute: int, value: ctypes._SimpleCData) -> bool:
    """Set one DWM attribute without ever making UI startup fail."""
    try:
        dwmapi = ctypes.WinDLL("dwmapi")
        setter = dwmapi.DwmSetWindowAttribute
        setter.argtypes = (
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        )
        setter.restype = ctypes.c_long

        result = setter(
            wintypes.HWND(hwnd),
            wintypes.DWORD(attribute),
            ctypes.byref(value),
            ctypes.sizeof(value),
        )
        return result == 0
    except (AttributeError, OSError):
        return False


def apply_native_dark_titlebar(window: QWidget) -> None:
    """Make the native Windows title bar match Lanfytuber's dark UI.

    On Windows versions that support caption colors, the bar is forced to
    black with white title text. Unsupported attributes simply fail silently.
    Other operating systems are left untouched.
    """
    if sys.platform != "win32":
        return

    hwnd = int(window.winId())

    dark_mode = wintypes.BOOL(True)
    _set_dwm_attribute(hwnd, _DWMWA_USE_IMMERSIVE_DARK_MODE, dark_mode)

    black = wintypes.DWORD(_BLACK)
    white = wintypes.DWORD(_WHITE)

    _set_dwm_attribute(hwnd, _DWMWA_BORDER_COLOR, black)
    _set_dwm_attribute(hwnd, _DWMWA_CAPTION_COLOR, black)
    _set_dwm_attribute(hwnd, _DWMWA_TEXT_COLOR, white)
