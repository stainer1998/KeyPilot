"""Diálogo para elegir una aplicación instalada, con buscador."""

from __future__ import annotations

import logging
import os
import threading
import unicodedata

from PySide6.QtCore import QFileInfo, QObject, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileIconProvider,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from shortcutkeyboard.core.apps import InstalledApp, list_installed_apps

log = logging.getLogger(__name__)

_cache: list[InstalledApp] | None = None
_KIND_LABEL = {"desktop": "Programa", "store": "App de Microsoft Store", "other": "Acceso directo"}


def _fold(text: str) -> str:
    """Minúsculas y sin tildes, para buscar "calcu" y encontrar "Calculadora"."""
    nfkd = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def prefetch() -> None:
    """Carga la lista en segundo plano para que el selector se abra al instante."""
    if _cache is not None:
        return

    def run() -> None:
        global _cache
        try:
            apps = list_installed_apps()
        except Exception:  # noqa: BLE001 - el selector lo reintentará y mostrará el error
            log.exception("Error precargando aplicaciones")
            return
        if _cache is None:
            _cache = apps

    threading.Thread(target=run, name="apps-prefetch", daemon=True).start()


class _Loader(QObject):
    """Carga la lista en otro hilo y la entrega al hilo de la interfaz con señales."""

    loaded = Signal(list)
    failed = Signal(str)

    def start(self) -> None:
        def run() -> None:
            try:
                self.loaded.emit(list_installed_apps())
            except Exception as e:  # noqa: BLE001
                log.exception("Error listando aplicaciones")
                self.failed.emit(str(e))

        threading.Thread(target=run, name="apps-loader", daemon=True).start()


class AppPickerDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Elegir aplicación")
        self.resize(480, 560)
        self.selected: InstalledApp | None = None
        self._icons = QFileIconProvider()
        self._apps: list[InstalledApp] = []

        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)

        self.list = QListWidget()
        self.list.setIconSize(QSize(24, 24))
        self.list.setUniformItemSizes(True)
        self.list.itemDoubleClicked.connect(lambda _item: self._accept())
        self.list.currentRowChanged.connect(self._update_buttons)

        self.status = QLabel()
        self.status.setStyleSheet("color: gray")
        refresh = QPushButton("Actualizar lista")
        refresh.clicked.connect(lambda: self._load(force=True))
        bottom_row = QHBoxLayout()
        bottom_row.addWidget(self.status, 1)
        bottom_row.addWidget(refresh)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self._accept)
        self.buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self.search)
        layout.addWidget(self.list)
        layout.addLayout(bottom_row)
        layout.addWidget(self.buttons)

        self._loader = _Loader(self)
        self._loader.loaded.connect(self._on_loaded)
        self._loader.failed.connect(lambda msg: self.status.setText(f"Error: {msg}"))
        self._load()

    # --- carga -----------------------------------------------------------
    def _load(self, force: bool = False) -> None:
        if _cache is not None and not force:
            self._on_loaded(_cache)
            return
        self.status.setText("Cargando aplicaciones…")
        self.list.clear()
        self._loader.start()

    def _on_loaded(self, apps: list[InstalledApp]) -> None:
        global _cache
        _cache = apps
        self._apps = apps
        self.list.clear()
        store_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_DesktopIcon)
        other_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_FileLinkIcon)
        for app in apps:
            if app.exe:
                icon = self._icons.icon(QFileInfo(os.path.expandvars(app.exe)))
            else:
                icon = store_icon if app.kind == "store" else other_icon
            item = QListWidgetItem(icon, app.name)
            item.setData(Qt.ItemDataRole.UserRole, app)
            item.setData(Qt.ItemDataRole.UserRole + 1, _fold(app.name))
            item.setToolTip(f"{_KIND_LABEL[app.kind]}\n{app.exe or app.target or app.app_id}")
            self.list.addItem(item)
        self._filter(self.search.text())
        self.search.setFocus()

    # --- búsqueda y selección -------------------------------------------
    def _filter(self, text: str) -> None:
        needle = _fold(text.strip())
        visible = 0
        first_visible = -1
        for row in range(self.list.count()):
            item = self.list.item(row)
            match = needle in item.data(Qt.ItemDataRole.UserRole + 1)
            item.setHidden(not match)
            if match:
                visible += 1
                if first_visible < 0:
                    first_visible = row
        if self._apps:
            self.status.setText(f"{visible} de {len(self._apps)} aplicaciones")
        if first_visible >= 0 and (self.list.currentItem() is None or self.list.currentItem().isHidden()):
            self.list.setCurrentRow(first_visible)
        self._update_buttons()

    def _update_buttons(self, *_args) -> None:
        item = self.list.currentItem()
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setEnabled(item is not None and not item.isHidden())

    def keyPressEvent(self, event) -> None:  # noqa: N802 (nombre de Qt)
        # Flechas desde el buscador: pasar a la lista sin tener que hacer clic.
        # (Escribir + Enter elige el primer resultado directamente.)
        if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.search.hasFocus():
            self.list.setFocus()
            return
        super().keyPressEvent(event)

    def _accept(self) -> None:
        item = self.list.currentItem()
        if item is None or item.isHidden():
            return
        self.selected = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
