"""Escucha atajos globales con la API nativa de Windows (RegisterHotKey).

RegisterHotKey asocia los atajos al hilo que los registra, así que el registro,
el bucle de mensajes y la anulación del registro ocurren todos en un hilo propio.
La tecla NO llega a la ventana activa (el atajo se "consume").
"""

from __future__ import annotations

import ctypes
import logging
import threading
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass

from keypilot.core.parser import Combo

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.PeekMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT,
]
user32.PeekMessageW.restype = wintypes.BOOL
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostThreadMessageW.restype = wintypes.BOOL
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
WM_USER = 0x0400
PM_NOREMOVE = 0x0000
MOD_NOREPEAT = 0x4000
ERROR_HOTKEY_ALREADY_REGISTERED = 1409


_PROBE_ID = 0xBFFF  # último id válido para aplicaciones; no lo usa el listener (empieza en 1)


def probe_available(combo: Combo) -> bool:
    """¿Está libre la combinación ahora mismo? Intenta registrarla y la libera al instante.

    Solo consulta: no deja nada registrado. Es fiable para detectar atajos de OTRAS
    aplicaciones cuando el motor de KeyPilot está en pausa; no detecta combinaciones que
    Windows reserva sin registrarlas (p. ej. Win+L), por eso False = "en uso" y True =
    "no se ha detectado conflicto", nunca "garantizado".
    """
    if user32.RegisterHotKey(None, _PROBE_ID, combo.modifiers | MOD_NOREPEAT, combo.vk):
        user32.UnregisterHotKey(None, _PROBE_ID)
        return True
    return False


@dataclass(frozen=True)
class Binding:
    combo: Combo
    callback: Callable[[], None]
    label: str = ""


@dataclass(frozen=True)
class RegistrationFailure:
    binding: Binding
    reason: str


class HotkeyListener:
    def __init__(self, bindings: list[Binding]):
        self._bindings = list(bindings)
        self._callbacks: dict[int, Binding] = {}
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._ready = threading.Event()
        self.failures: list[RegistrationFailure] = []

    def start(self, timeout: float = 5.0) -> list[RegistrationFailure]:
        """Arranca el hilo y devuelve los atajos que no se pudieron registrar."""
        self._thread = threading.Thread(target=self._run, name="HotkeyListener", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout):
            raise RuntimeError("El listener de atajos no arrancó a tiempo")
        return self.failures

    def stop(self, timeout: float = 5.0) -> None:
        if self._thread and self._thread.is_alive():
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            self._thread.join(timeout)
        self._thread = None

    def _run(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()
        msg = wintypes.MSG()
        # Fuerza la creación de la cola de mensajes para que PostThreadMessage funcione.
        user32.PeekMessageW(ctypes.byref(msg), None, WM_USER, WM_USER, PM_NOREMOVE)

        registered: list[int] = []
        try:
            for hotkey_id, b in enumerate(self._bindings, start=1):
                ok = user32.RegisterHotKey(None, hotkey_id, b.combo.modifiers | MOD_NOREPEAT, b.combo.vk)
                if ok:
                    registered.append(hotkey_id)
                    self._callbacks[hotkey_id] = b
                    log.info("Atajo registrado: %s (%s)", b.combo, b.label)
                else:
                    err = ctypes.get_last_error()
                    reason = (
                        "ya lo usa otra aplicación o Windows"
                        if err == ERROR_HOTKEY_ALREADY_REGISTERED
                        else f"error de Windows {err}"
                    )
                    self.failures.append(RegistrationFailure(b, reason))
                    log.warning("No se pudo registrar %s (%s): %s", b.combo, b.label, reason)
        finally:
            self._ready.set()

        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    b = self._callbacks.get(msg.wParam)
                    if b is None:
                        continue
                    try:
                        b.callback()
                    except Exception:
                        log.exception("Error ejecutando el atajo %s (%s)", b.combo, b.label)
        finally:
            for hotkey_id in registered:
                user32.UnregisterHotKey(None, hotkey_id)
            log.info("Listener detenido")
