"""Busca las ventanas de una aplicación y las trae al frente (API Win32)."""

from __future__ import annotations

import ctypes
import logging
import os
from ctypes import wintypes

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

_EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.EnumWindows.argtypes = [_EnumWindowsProc, wintypes.LPARAM]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindow.restype = wintypes.HWND
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD),
]
kernel32.GetPackageFamilyName.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_uint32), wintypes.LPWSTR]
kernel32.GetPackageFamilyName.restype = ctypes.c_long
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
GW_OWNER = 4
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
DWMWA_CLOAKED = 14
SW_RESTORE = 9


def _norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(path))


def _process_identity(pid: int) -> tuple[str | None, str | None]:
    """(ruta del ejecutable, package family name) de un proceso."""
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return None, None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buf))
        path = buf.value if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) else None
        fam = ctypes.create_unicode_buffer(256)
        fam_len = ctypes.c_uint32(len(fam))
        family = fam.value if kernel32.GetPackageFamilyName(h, ctypes.byref(fam_len), fam) == 0 else None
        return path, family
    finally:
        kernel32.CloseHandle(h)


def _is_app_window(hwnd: int) -> bool:
    """Ventana principal de una aplicación (lo que sale en Alt+Tab)."""
    if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, GW_OWNER):
        return False
    if user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
        return False
    if user32.GetWindowTextLengthW(hwnd) == 0:
        return False
    cloaked = ctypes.c_int(0)
    dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
    return not cloaked.value


def find_windows(exe_path: str | None = None, package_family: str | None = None) -> list[int]:
    """Ventanas de la app, en orden Z (la primera es la que está más arriba)."""
    want_exe = _norm(exe_path) if exe_path else None
    want_family = package_family.lower() if package_family else None
    cache: dict[int, bool] = {}
    found: list[int] = []

    def matches(pid: int) -> bool:
        if pid not in cache:
            path, family = _process_identity(pid)
            cache[pid] = bool(
                (want_exe and path and _norm(path) == want_exe)
                or (want_family and family and family.lower() == want_family)
            )
        return cache[pid]

    @_EnumWindowsProc
    def callback(hwnd, _lparam):
        if _is_app_window(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if matches(pid.value):
                found.append(hwnd)
        return True

    user32.EnumWindows(callback, 0)
    return found


def pick_window(windows: list[int], foreground: int | None) -> int:
    """Si la app ya está delante, elige la ventana más al fondo: así cada pulsación
    rota por todas sus ventanas. Si no, la más reciente."""
    if foreground in windows and len(windows) > 1:
        return windows[-1]
    return windows[0]


def activate(hwnd: int) -> bool:
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    if user32.SetForegroundWindow(hwnd):
        return True
    # Windows a veces bloquea el cambio de foco: nos "unimos" al hilo de la ventana activa.
    fg = user32.GetForegroundWindow()
    fg_thread = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    me = kernel32.GetCurrentThreadId()
    if fg_thread and fg_thread != me:
        user32.AttachThreadInput(me, fg_thread, True)
        try:
            user32.BringWindowToTop(hwnd)
            ok = bool(user32.SetForegroundWindow(hwnd))
        finally:
            user32.AttachThreadInput(me, fg_thread, False)
        return ok
    return False


def focus_app(exe_path: str | None = None, package_family: str | None = None) -> bool:
    """Trae al frente una ventana de la app. False si no tiene ninguna abierta."""
    windows = find_windows(exe_path, package_family)
    if not windows:
        return False
    hwnd = pick_window(windows, user32.GetForegroundWindow())
    ok = activate(hwnd)
    log.info("Enfocando ventana existente %s (%s)", hwnd, "ok" if ok else "Windows lo bloqueó")
    return True
