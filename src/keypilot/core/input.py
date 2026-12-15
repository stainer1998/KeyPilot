"""Teclado simulado (SendInput) y portapapeles de Windows, con ctypes.

Todo es seguro de llamar desde un hilo que no sea el de la interfaz.
"""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

ULONG_PTR = ctypes.c_size_t

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN = 0x10, 0x11, 0x12, 0x5B, 0x5C
VK_RETURN, VK_TAB = 0x0D, 0x09
_MODIFIER_VKS = (VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN)


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    # MOUSEINPUT es el miembro más grande: fija el tamaño correcto de INPUT.
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short

user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.CloseClipboard.argtypes = []
user32.EmptyClipboard.argtypes = []
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE
user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
user32.RegisterClipboardFormatW.restype = wintypes.UINT
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalFree.restype = wintypes.HGLOBAL

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002


# --- teclado -------------------------------------------------------------
def _key(vk: int = 0, scan: int = 0, flags: int = 0) -> INPUT:
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
    return inp


def _send(inputs: list[INPUT]) -> None:
    if not inputs:
        return
    arr = (INPUT * len(inputs))(*inputs)
    sent = user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        raise OSError(f"SendInput solo envió {sent}/{len(inputs)} eventos (¿ventana de administrador?)")


def modifiers_down() -> bool:
    return any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in _MODIFIER_VKS)


def wait_modifiers_released(timeout: float = 2.0) -> bool:
    """Espera a que el usuario suelte Ctrl/Alt/Shift/Win (las del atajo)."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if not modifiers_down():
            return True
        time.sleep(0.02)
    return False


def press_combo(*vks: int) -> None:
    """Pulsa y suelta una combinación, p. ej. press_combo(VK_CONTROL, ord("V"))."""
    _send([_key(vk) for vk in vks] + [_key(vk, flags=KEYEVENTF_KEYUP) for vk in reversed(vks)])


def text_to_inputs(text: str) -> list[INPUT]:
    """Eventos para teclear `text` tal cual, independientemente de la distribución del teclado."""
    inputs: list[INPUT] = []
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    for ch in text:
        if ch == "\n":
            inputs += [_key(VK_RETURN), _key(VK_RETURN, flags=KEYEVENTF_KEYUP)]
        elif ch == "\t":
            inputs += [_key(VK_TAB), _key(VK_TAB, flags=KEYEVENTF_KEYUP)]
        else:
            # Los caracteres fuera del BMP (emojis) van como dos unidades UTF-16.
            data = ch.encode("utf-16-le")
            for i in range(0, len(data), 2):
                unit = int.from_bytes(data[i : i + 2], "little")
                inputs += [
                    _key(scan=unit, flags=KEYEVENTF_UNICODE),
                    _key(scan=unit, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP),
                ]
    return inputs


def type_text(text: str, chunk: int = 200) -> None:
    inputs = text_to_inputs(text)
    for i in range(0, len(inputs), chunk):
        _send(inputs[i : i + chunk])
        time.sleep(0.005)


# --- portapapeles --------------------------------------------------------
class _Clipboard:
    def __enter__(self):
        for _ in range(25):  # otra app puede tenerlo abierto un instante
            if user32.OpenClipboard(None):
                return self
            time.sleep(0.02)
        raise OSError("No se pudo abrir el portapapeles (lo está usando otra aplicación)")

    def __exit__(self, *exc):
        user32.CloseClipboard()


def _set_data(fmt: int, data: bytes) -> None:
    h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not h:
        raise MemoryError("GlobalAlloc falló")
    ptr = kernel32.GlobalLock(h)
    ctypes.memmove(ptr, data, len(data))
    kernel32.GlobalUnlock(h)
    if not user32.SetClipboardData(fmt, h):
        kernel32.GlobalFree(h)  # solo si Windows no se quedó con él
        raise OSError("SetClipboardData falló")


def get_clipboard_text() -> str | None:
    with _Clipboard():
        h = user32.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return None
        ptr = kernel32.GlobalLock(h)
        try:
            return ctypes.wstring_at(ptr) if ptr else None
        finally:
            kernel32.GlobalUnlock(h)


def set_clipboard_text(text: str, keep_out_of_history: bool = False) -> None:
    with _Clipboard():
        user32.EmptyClipboard()
        _set_data(CF_UNICODETEXT, (text + "\0").encode("utf-16-le"))
        if keep_out_of_history:
            # Formatos documentados por Microsoft para no aparecer en Win+V ni en la nube.
            zero = (0).to_bytes(4, "little")
            for name in ("CanIncludeInClipboardHistory", "CanUploadToCloudClipboard"):
                _set_data(user32.RegisterClipboardFormatW(name), zero)


def paste_text(text: str, restore: bool = True) -> None:
    """Pega `text` en la ventana activa usando el portapapeles, y después lo restaura."""
    previous = get_clipboard_text() if restore else None
    set_clipboard_text(text, keep_out_of_history=True)
    press_combo(VK_CONTROL, ord("V"))
    if previous is not None:
        time.sleep(0.4)  # la app destino lee el portapapeles de forma asíncrona
        if get_clipboard_text() == text:  # no pisar si el usuario copió algo entretanto
            set_clipboard_text(previous)
