"""Win32 helpers for the scrcpy window (find / focus / close / geometry)."""
from __future__ import annotations
import sys

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    WM_CLOSE, SW_RESTORE = 0x0010, 9
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    _ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.MonitorFromWindow.restype = ctypes.c_void_p
    user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.IsZoomed.argtypes = [wintypes.HWND]


def find_window_by_title(title: str, pid: int = 0) -> int:
    """HWND of a visible top-level window titled `title` (owned by process `pid` if given), or 0."""
    if not IS_WINDOWS:
        return 0
    found = []

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        if pid:
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value != pid:
                return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value == title:
                found.append(hwnd)
                return False
        return True

    user32.EnumWindows(_ENUM(cb), 0)
    return found[0] if found else 0


def is_window(hwnd: int) -> bool:
    return bool(IS_WINDOWS and hwnd and user32.IsWindow(hwnd))


def fit_window(hwnd: int, vw: int, vh: int, anchor: str = "center") -> bool:
    """Resize the (non-fullscreen, non-maximized) window so its client area matches the
    video aspect ratio vw:vh, e.g. after the phone rotates. Returns True if it resized."""
    from .geometry import aspect_ok, fit_size
    if not is_window(hwnd) or vw <= 0 or vh <= 0:
        return False
    if user32.IsIconic(hwnd) or user32.IsZoomed(hwnd):
        return False
    rc, cl = wintypes.RECT(), wintypes.RECT()
    if not (user32.GetWindowRect(hwnd, ctypes.byref(rc)) and user32.GetClientRect(hwnd, ctypes.byref(cl))):
        return False
    ow, oh = rc.right - rc.left, rc.bottom - rc.top
    cw, ch = cl.right - cl.left, cl.bottom - cl.top
    if cw <= 0 or ch <= 0 or aspect_ok(cw, ch, vw, vh):
        return False
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    hmon = user32.MonitorFromWindow(hwnd, 2)          # MONITOR_DEFAULTTONEAREST
    if not (hmon and user32.GetMonitorInfoW(hmon, ctypes.byref(mi))):
        return False
    mon, work = mi.rcMonitor, mi.rcWork
    if ow >= mon.right - mon.left and oh >= mon.bottom - mon.top:
        return False                                  # fullscreen: leave it alone
    dx, dy = ow - cw, oh - ch
    nw, nh = fit_size(cw, ch, vw, vh, work.right - work.left - dx, work.bottom - work.top - dy)
    new_ow, new_oh = nw + dx, nh + dy
    x = rc.right - new_ow if anchor == "right" else rc.left + (ow - new_ow) // 2
    y = rc.top + (oh - new_oh) // 2
    x = min(max(x, work.left), max(work.right - new_ow, work.left))
    y = min(max(y, work.top), max(work.bottom - new_oh, work.top))
    return bool(user32.SetWindowPos(hwnd, None, x, y, new_ow, new_oh, 0x0004 | 0x0010))  # NOZORDER|NOACTIVATE


def focus(hwnd: int) -> None:
    if is_window(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetForegroundWindow(hwnd)


def post_close(hwnd: int) -> None:
    if IS_WINDOWS and hwnd:
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
