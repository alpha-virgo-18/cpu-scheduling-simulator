"""Windows title bar colour: a dark title bar while the app uses its dark theme.

This is an ordinary per-window setting (DWMWA_USE_IMMERSIVE_DARK_MODE) applied to the
app's own windows; nothing on the system is changed. On other platforms, and on Qt's
off-screen test platform, it does nothing.
"""
from __future__ import annotations

import logging
import sys

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget

DWMWA_USE_IMMERSIVE_DARK_MODE = 20  # Windows 10 20H1 and later, Windows 11
DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19  # Windows 10 1809 - 1909
_SWP_FLAGS = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020  # NOSIZE|NOMOVE|NOZORDER|NOACTIVATE|FRAMECHANGED

_api = None


def _windows_api():
    """dwmapi/user32 with their own function objects (argtypes set here only)."""
    global _api
    if _api is None:
        import ctypes
        from ctypes import wintypes
        dwm = ctypes.WinDLL("dwmapi")
        user32 = ctypes.WinDLL("user32")
        dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p,
                                              wintypes.DWORD]
        dwm.DwmSetWindowAttribute.restype = ctypes.c_long  # HRESULT
        user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, wintypes.UINT]
        user32.SetWindowPos.restype = wintypes.BOOL
        _api = (ctypes, dwm, user32)
    return _api


def supported() -> bool:
    return sys.platform == "win32" and QGuiApplication.platformName() == "windows"


APP_USER_MODEL_ID = "CPUSchedulingSimulator.Desktop"


def set_app_user_model_id(app_id: str = APP_USER_MODEL_ID) -> bool:
    """Give this process its own taskbar identity (call before the first window appears).

    The app runs as python.exe; without its own ID Windows groups the window under Python
    and shows Python's icon in the taskbar. This only labels the running process.
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        shell32 = ctypes.WinDLL("shell32")
        shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [ctypes.c_wchar_p]
        shell32.SetCurrentProcessExplicitAppUserModelID.restype = ctypes.c_long
        return shell32.SetCurrentProcessExplicitAppUserModelID(app_id) == 0
    except (OSError, AttributeError) as exc:
        logging.getLogger("cpu_scheduler").warning("Taskbar identity not set: %s", exc)
        return False


def current_app_user_model_id() -> str | None:
    """The taskbar identity Windows has for this process (None when unset)."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes
    shell32 = ctypes.WinDLL("shell32")
    ole32 = ctypes.WinDLL("ole32")
    shell32.GetCurrentProcessExplicitAppUserModelID.argtypes = [
        ctypes.POINTER(wintypes.LPWSTR)]
    shell32.GetCurrentProcessExplicitAppUserModelID.restype = ctypes.c_long
    value = wintypes.LPWSTR()
    if shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(value)) != 0:
        return None
    try:
        return value.value
    finally:
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree(value)


def set_dark_title_bar(window: QWidget, dark: bool) -> bool:
    """Make ``window``'s title bar dark (or light). Returns True when Windows accepted it."""
    if not supported() or window is None or not window.isWindow():
        return False
    try:
        ctypes, dwm, user32 = _windows_api()
        hwnd = int(window.winId())
        value = ctypes.c_int(1 if dark else 0)
        for attribute in (DWMWA_USE_IMMERSIVE_DARK_MODE, DWMWA_USE_IMMERSIVE_DARK_MODE_OLD):
            if dwm.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value),
                                         ctypes.sizeof(value)) == 0:
                break
        else:
            return False
        # Repaint the frame now; otherwise the colour changes only on the next activation.
        user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, _SWP_FLAGS)
        return True
    except (OSError, AttributeError, ValueError) as exc:  # very old Windows: keep the default
        logging.getLogger("cpu_scheduler").debug("Title bar colour not changed: %s", exc)
        return False
