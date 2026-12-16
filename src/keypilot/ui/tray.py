"""Icono de bandeja: punto central de la app y dueño del ciclo de vida de la ventana.

Ciclo de la ventana (no modal):
  abrir  → recordar si el motor ya estaba en pausa → pausar → ventana sobre una copia
  cerrar → (si se guardó) store.save + manager.apply → reanudar si no estaba en pausa
Mientras la ventana está abierta, «Pausar atajos» y «Recargar» se desactivan para que
nada reanude el motor a mitad de la edición.
"""

from __future__ import annotations

import logging
import os

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from keypilot import APP_NAME
from keypilot.config import settings as app_settings
from keypilot.config import store
from keypilot.config.models import Config, ConfigError
from keypilot.config.settings import AppSettings
from keypilot.core import autostart
from keypilot.core.listener import probe_available
from keypilot.core.manager import HotkeyManager
from keypilot.ui import resources
from keypilot.ui.themes.theme_manager import current, tokens

log = logging.getLogger(__name__)


class TrayApp(QObject):
    # El listener corre en otro hilo: los errores llegan a la interfaz con una señal.
    error = Signal(str, str)

    def __init__(self, app: QApplication, settings: AppSettings | None = None, manager: HotkeyManager | None = None):
        super().__init__()
        self.app = app
        self.settings = settings or app_settings.load()
        self.config_path = store.config_path()
        self.manager = manager or HotkeyManager(on_error=self.error.emit)
        self.error.connect(self._notify_error)
        self.window = None
        self._was_paused = False
        self._quitting = False

        self.tray = QSystemTrayIcon(resources.app_icon(), self)
        self.tray.setToolTip(APP_NAME)
        self.tray.activated.connect(self._on_activated)

        menu = QMenu()
        self.open_action = menu.addAction("Abrir KeyPilot", self.open_window)
        menu.setDefaultAction(self.open_action)
        self.json_action = menu.addAction("Abrir config.json", self._open_json)
        self.reload_action = menu.addAction("Recargar configuración", self.reload)
        menu.addSeparator()
        self.pause_action = QAction("Pausar atajos", menu, checkable=True)
        self.pause_action.toggled.connect(self._toggle_pause)
        menu.addAction(self.pause_action)
        self.autostart_action = QAction("Iniciar con Windows", menu, checkable=True)
        self.autostart_action.setChecked(self._autostart_enabled())
        self.autostart_action.toggled.connect(self._toggle_autostart)
        menu.addAction(self.autostart_action)
        menu.addSeparator()
        self.quit_action = menu.addAction("Salir", self.quit)
        menu.aboutToShow.connect(self._sync_menu)
        self.tray.setContextMenu(menu)
        self._menu = menu
        self._apply_icons()
        if current():
            current().changed.connect(self._apply_icons)

        # Recarga automática al guardar el JSON desde un editor de texto.
        self.watcher = QFileSystemWatcher([str(self.config_path)], self)
        self._reload_timer = QTimer(self, singleShot=True, interval=300)
        self._reload_timer.timeout.connect(self.reload)
        self.watcher.fileChanged.connect(self._on_file_changed)

    def start(self) -> None:
        self.tray.show()
        self.reload(initial=True)

    # --- configuración -------------------------------------------------
    def reload(self, initial: bool = False) -> None:
        if self.window is not None:
            return  # no pisar la edición en curso
        try:
            cfg = store.load(self.config_path)
        except ConfigError as e:
            self._notify_error("Error en config.json", str(e))
            return
        if not initial and cfg.to_dict() == self.manager.config.to_dict():
            # El aviso del watcher tras guardar desde la ventana (o un guardado sin cambios):
            # ya está aplicado, no hace falta volver a registrar los atajos.
            self._watch_again()
            return
        warnings = self.manager.apply(cfg)
        self._watch_again()
        if warnings:
            self._notify_error("Algunos atajos no se activaron", "\n".join(warnings))
        elif initial and self.settings.startup_notification:
            if cfg.hotkeys:
                text = f"{self._active(cfg)} atajos activos"
            else:  # primera vez: aún no hay atajos
                text = "Aún no tienes atajos. Haz doble clic en este icono para crear el primero."
            self.tray.showMessage(APP_NAME, text, QSystemTrayIcon.MessageIcon.Information, 4000)
        self._update_tooltip(cfg)

    @staticmethod
    def _active(cfg: Config) -> int:
        return sum(1 for h in cfg.hotkeys if h.enabled)

    def _update_tooltip(self, cfg: Config) -> None:
        self.tray.setToolTip(f"{APP_NAME} — {self._active(cfg)} activos")

    def _on_file_changed(self, _path: str) -> None:
        if self.window is None:
            self._reload_timer.start()

    def _watch_again(self) -> None:
        # Muchos editores reemplazan el archivo al guardar y el watcher lo pierde.
        if str(self.config_path) not in self.watcher.files() and self.config_path.exists():
            self.watcher.addPath(str(self.config_path))

    # --- ventana -------------------------------------------------------
    def open_window(self) -> None:
        if self.window is not None:
            self.window.showNormal()
            self.window.raise_()
            self.window.activateWindow()
            return
        from keypilot.ui.main_window import MainWindow

        self._was_paused = self.manager.paused
        self.manager.pause()  # para poder grabar combinaciones que ya están registradas
        self.window = MainWindow(self.manager.config, self.settings, probe=probe_available)
        self.window.finished.connect(self._on_window_finished)
        self._set_editing(True)
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def _on_window_finished(self, saved: bool, cfg: Config) -> None:
        self.window = None
        try:
            if saved:
                try:
                    store.save(cfg, self.config_path)
                except OSError as e:
                    self._notify_error("No se pudo guardar config.json", str(e))
                else:
                    self.manager.apply(cfg)  # en pausa: solo guarda la config; se activa al reanudar
                    self._update_tooltip(cfg)
        finally:
            self._set_editing(False)
            if not self._was_paused and not self._quitting:
                warnings = self.manager.resume()
                if warnings:
                    self._notify_error("Algunos atajos no se activaron", "\n".join(warnings))
            self._watch_again()

    def _set_editing(self, editing: bool) -> None:
        self.pause_action.setEnabled(not editing)
        self.reload_action.setEnabled(not editing)

    # --- acciones del menú ---------------------------------------------
    def _open_json(self) -> None:
        try:
            os.startfile(str(self.config_path))  # type: ignore[attr-defined]
        except OSError as e:
            self._notify_error("No se pudo abrir config.json", str(e))

    def _toggle_pause(self, paused: bool) -> None:
        if paused:
            self.manager.pause()
        else:
            warnings = self.manager.resume()
            if warnings:
                self._notify_error("Algunos atajos no se activaron", "\n".join(warnings))
        self.tray.setIcon(resources.app_icon(paused))

    @staticmethod
    def _autostart_enabled() -> bool:
        try:
            return autostart.is_enabled()
        except OSError:
            return False

    def _toggle_autostart(self, enabled: bool) -> None:
        try:
            autostart.enable() if enabled else autostart.disable()
        except OSError as e:
            self._notify_error("No se pudo cambiar el inicio automático", str(e))

    def _sync_menu(self) -> None:
        # Configuración también puede cambiar el inicio automático.
        self.autostart_action.blockSignals(True)
        self.autostart_action.setChecked(self._autostart_enabled())
        self.autostart_action.blockSignals(False)

    def _apply_icons(self) -> None:
        color = tokens()["text"]
        self.open_action.setIcon(resources.icon("keyboard", color, 16))
        self.json_action.setIcon(resources.icon("file", color, 16))
        self.reload_action.setIcon(resources.icon("refresh", color, 16))
        self.pause_action.setIcon(resources.icon("pause", color, 16))
        self.quit_action.setIcon(resources.icon("logout", color, 16))

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.open_window()

    def _notify_error(self, title: str, message: str) -> None:
        log.warning("%s: %s", title, message)
        self.tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Warning, 6000)

    def quit(self) -> None:
        self._quitting = True
        if self.window is not None:
            self.window.force_close()  # descarta lo no guardado y cierra el ciclo (finished)
        self.manager.shutdown()
        self.tray.hide()
        self.app.quit()
