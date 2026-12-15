"""Punto de entrada: python -m keypilot"""

from __future__ import annotations

import ctypes
import logging
import sys
from logging.handlers import RotatingFileHandler

from keypilot import APP_NAME, LEGACY_APP_NAME, __version__
from keypilot.config import store

_MUTEX_NAME = f"Local\\{APP_NAME}-single-instance"
_LEGACY_MUTEX_NAME = f"Local\\{LEGACY_APP_NAME}-single-instance"
ERROR_ALREADY_EXISTS = 183
SYNCHRONIZE = 0x00100000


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


def _legacy_instance_running() -> bool:
    """¿Sigue abierta la versión anterior (shortcutkeyboard)? Registraría los mismos atajos."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenMutexW.restype = ctypes.c_void_p
    handle = kernel32.OpenMutexW(SYNCHRONIZE, False, _LEGACY_MUTEX_NAME)
    if not handle:
        return False
    kernel32.CloseHandle(ctypes.c_void_p(handle))
    return True


def main() -> int:
    _setup_logging()
    mutex = _acquire_single_instance()
    if mutex is None:
        logging.info("Ya hay una instancia en marcha; salgo.")
        return 0

    from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

    from keypilot.ui.tray import TrayApp

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)

    from keypilot.config import settings as app_settings
    from keypilot.core import autostart
    from keypilot.ui import resources
    from keypilot.ui.themes import theme_manager

    # El tema va antes de cualquier ventana (también de los avisos de abajo).
    settings = app_settings.load()
    theme_manager.install(app, settings.theme)
    app.setWindowIcon(resources.app_icon())

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(None, APP_NAME, "La bandeja del sistema no está disponible.")
        return 1

    if _legacy_instance_running():
        from keypilot.ui.dialogs import messages

        messages.warn(
            None,
            APP_NAME,
            "La versión anterior (shortcutkeyboard) sigue abierta y usa los mismos atajos.\n\n"
            "Ciérrala desde su icono en la bandeja (clic derecho → Salir) y vuelve a abrir KeyPilot.",
        )
        return 1

    # Migración desde la versión anterior: configuración e inicio con Windows.
    try:
        if store.migrate_legacy_config():
            logging.info("Se ha importado la configuración de shortcutkeyboard")
        if autostart.migrate_legacy():
            logging.info("Inicio con Windows migrado de shortcutkeyboard a KeyPilot")
        else:
            autostart.refresh_if_enabled()
    except OSError:
        logging.exception("Error migrando desde la versión anterior")

    tray = TrayApp(app, settings)
    tray.start()
    logging.info("Configuración: %s", store.config_path())
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
