"""Icono de bandeja: punto central de la app."""

from __future__ import annotations

import logging
import os

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from shortcutkeyboard.config import store
from shortcutkeyboard.config.models import ConfigError
from shortcutkeyboard.core import autostart
from shortcutkeyboard.core.manager import HotkeyManager
from shortcutkeyboard.ui.editor import EditorWindow
from shortcutkeyboard.ui.icon import make_icon

log = logging.getLogger(__name__)


class TrayApp(QObject):
    # El listener corre en otro hilo: los errores llegan a la interfaz con una señal.
    error = Signal(str, str)

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.config_path = store.config_path()
        self.manager = HotkeyManager(on_error=self.error.emit)
        self.error.connect(self._notify_error)

        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip("Gestor de atajos")
        self.tray.activated.connect(self._on_activated)

        menu = QMenu()
        menu.addAction("Gestionar atajos…", self.open_editor)
        menu.addAction("Abrir config.json", self._open_json)
        menu.addAction("Recargar configuración", self.reload)
        menu.addSeparator()
        self.pause_action = QAction("Pausar atajos", menu, checkable=True)
        self.pause_action.toggled.connect(self._toggle_pause)
        menu.addAction(self.pause_action)
        self.autostart_action = QAction("Iniciar con Windows", menu, checkable=True)
        self.autostart_action.setChecked(autostart.is_enabled())
        self.autostart_action.toggled.connect(self._toggle_autostart)
        menu.addAction(self.autostart_action)
        menu.addSeparator()
        menu.addAction("Salir", self.quit)
        self.tray.setContextMenu(menu)
        self._menu = menu

        # Recarga automática al guardar el JSON desde un editor de texto.
        self.watcher = QFileSystemWatcher([str(self.config_path)], self)
        self._reload_timer = QTimer(self, singleShot=True, interval=300)
        self._reload_timer.timeout.connect(self.reload)
        self.watcher.fileChanged.connect(self._on_file_changed)
        self._editor_open = False

    def start(self) -> None:
        self.tray.show()
        self.reload(initial=True)

    # --- configuración -------------------------------------------------
    def reload(self, initial: bool = False) -> None:
        try:
            cfg = store.load(self.config_path)
        except ConfigError as e:
            self._notify_error("Error en config.json", str(e))
            return
        warnings = self.manager.apply(cfg)
        self._watch_again()
        active = sum(1 for h in cfg.hotkeys if h.enabled)
        if warnings:
            self._notify_error("Algunos atajos no se activaron", "\n".join(warnings))
        elif initial:
            self.tray.showMessage(
                "Gestor de atajos", f"{active} atajos activos", QSystemTrayIcon.MessageIcon.Information, 2500
            )
        self.tray.setToolTip(f"Gestor de atajos — {active} activos")

    def _on_file_changed(self, _path: str) -> None:
        if not self._editor_open:
            self._reload_timer.start()

    def _watch_again(self) -> None:
        # Muchos editores reemplazan el archivo al guardar y el watcher lo pierde.
        if str(self.config_path) not in self.watcher.files() and self.config_path.exists():
            self.watcher.addPath(str(self.config_path))

    # --- acciones del menú ---------------------------------------------
    def open_editor(self) -> None:
        if self._editor_open:
            return
        self._editor_open = True
        was_paused = self.manager.paused
        self.manager.pause()  # para poder grabar combinaciones que ya están registradas
        try:
            editor = EditorWindow(self.manager.config)
            editor.setWindowIcon(make_icon())
            if editor.exec():
                store.save(editor.config, self.config_path)
                self.manager.apply(editor.config)
        finally:
            self._editor_open = False
            if not was_paused:
                warnings = self.manager.resume()
                if warnings:
                    self._notify_error("Algunos atajos no se activaron", "\n".join(warnings))
            self._watch_again()

    def _open_json(self) -> None:
        os.startfile(str(self.config_path))  # type: ignore[attr-defined]

    def _toggle_pause(self, paused: bool) -> None:
        if paused:
            self.manager.pause()
        else:
            warnings = self.manager.resume()
            if warnings:
                self._notify_error("Algunos atajos no se activaron", "\n".join(warnings))
        self.tray.setIcon(make_icon(paused))

    def _toggle_autostart(self, enabled: bool) -> None:
        try:
            autostart.enable() if enabled else autostart.disable()
        except OSError as e:
            self._notify_error("No se pudo cambiar el inicio automático", str(e))

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.open_editor()

    def _notify_error(self, title: str, message: str) -> None:
        log.warning("%s: %s", title, message)
        self.tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Warning, 6000)

    def quit(self) -> None:
        self.manager.shutdown()
        self.tray.hide()
        self.app.quit()
