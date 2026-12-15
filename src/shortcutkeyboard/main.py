"""Punto de entrada: python -m shortcutkeyboard"""

from __future__ import annotations

import ctypes
import logging
import sys
from logging.handlers import RotatingFileHandler

from shortcutkeyboard.config import store

_MUTEX_NAME = "Local\\shortcutkeyboard-single-instance"
ERROR_ALREADY_EXISTS = 183


def _setup_logging() -> None:
    handlers: list[logging.Handler] = [
        RotatingFileHandler(store.app_dir() / "app.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    ]
    if sys.stderr:  # no existe con pythonw / .exe sin consola
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


def _acquire_single_instance():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, _MUTEX_NAME)
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        return None
    return handle


def main() -> int:
    _setup_logging()
    mutex = _acquire_single_instance()
    if mutex is None:
        logging.info("Ya hay una instancia en marcha; salgo.")
        return 0

    from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

    from shortcutkeyboard.ui.tray import TrayApp

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(None, "Gestor de atajos", "La bandeja del sistema no está disponible.")
        return 1

    from shortcutkeyboard.core import autostart
    from shortcutkeyboard.ui.icon import make_icon

    app.setWindowIcon(make_icon())
    try:
        autostart.refresh_if_enabled()
    except OSError:
        logging.exception("No se pudo actualizar el inicio automático")

    tray = TrayApp(app)
    tray.start()
    logging.info("Configuración: %s", store.config_path())
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
