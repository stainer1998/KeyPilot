"""Arranque con Windows mediante HKCU\\...\\CurrentVersion\\Run (no requiere administrador)."""

from __future__ import annotations

import sys
import winreg
from pathlib import Path

from keypilot import APP_NAME, LEGACY_APP_NAME, MODULE_NAME

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def startup_command() -> str:
    """Comando que se ejecutará al iniciar sesión."""
    if getattr(sys, "frozen", False):  # .exe de PyInstaller
        return f'"{sys.executable}"'
    # Desde el código fuente: pythonw para que no salga consola.
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return f'"{pythonw if pythonw.exists() else exe}" -m {MODULE_NAME}'


def is_enabled(key_path: str = RUN_KEY, name: str = APP_NAME) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            winreg.QueryValueEx(key, name)
            return True
    except FileNotFoundError:
        return False


def enable(command: str | None = None, key_path: str = RUN_KEY, name: str = APP_NAME) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, command or startup_command())


def disable(key_path: str = RUN_KEY, name: str = APP_NAME) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        pass


def refresh_if_enabled() -> None:
    """Si el .exe se movió de carpeta, actualiza la ruta guardada."""
    if is_enabled():
        enable()


def migrate_legacy(key_path: str = RUN_KEY) -> bool:
    """Si la versión anterior (shortcutkeyboard) arrancaba con Windows, sustituye esa
    entrada por la de KeyPilot. True si migró."""
    if not is_enabled(key_path, LEGACY_APP_NAME):
        return False
    disable(key_path, LEGACY_APP_NAME)
    enable(key_path=key_path)
    return True
