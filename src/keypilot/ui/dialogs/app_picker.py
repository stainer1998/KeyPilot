"""Diálogo para elegir una aplicación instalada, con buscador."""

from __future__ import annotations

import logging
import os
import threading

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
    QVBoxLayout,
    QWidget,
)

from keypilot.core.apps import InstalledApp, list_installed_apps
from keypilot.ui import resources
from keypilot.ui.search import fold
from keypilot.ui.style_util import styled
from keypilot.ui.themes import tokens as T
from keypilot.ui.themes.theme_manager import tokens

log = logging.getLogger(__name__)

_cache: list[InstalledApp] | None = None
_KIND_LABEL = {"desktop": "Programa", "store": "App de Microsoft Store", "other": "Acceso directo"}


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
        self.search.setPlaceholderText("Buscar aplicación…")
        self.search.setProperty("role", "search")
        self.search.setAccessibleName("Buscar aplicación")
        self.search.addAction(resources.icon("search", tokens()["text_muted"], 16), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)

        self.list = QListWidget()
        self.list.setIconSize(QSize(24, 24))
        self.list.setUniformItemSizes(True)
        self.list.itemDoubleClicked.connect(lambda _item: self._accept())
        self.list.currentRowChanged.connect(self._update_buttons)

        self.status = styled(QLabel(), role="small")
        refresh = QPushButton("Actualizar lista")
        refresh.setIcon(resources.icon("refresh", tokens()["text_muted"], 16))
        refresh.clicked.connect(lambda: self._load(force=True))
        bottom_row = QHBoxLayout()
        bottom_row.addWidget(self.status, 1)
        bottom_row.addWidget(refresh)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setText("Elegir")
        ok.setProperty("variant", "primary")
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        self.buttons.accepted.connect(self._accept)
        self.buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(T.CONTENT_MARGIN, T.CONTENT_MARGIN, T.CONTENT_MARGIN, T.CONTENT_MARGIN)
        layout.setSpacing(12)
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
        store_icon = resources.icon("grid", tokens()["text_muted"], 24)
        other_icon = resources.icon("external", tokens()["text_muted"], 24)
        for app in apps:
            if app.exe:
                icon = self._icons.icon(QFileInfo(os.path.expandvars(app.exe)))
            else:
                icon = store_icon if app.kind == "store" else other_icon
            item = QListWidgetItem(icon, app.name)
            item.setData(Qt.ItemDataRole.UserRole, app)
            item.setData(Qt.ItemDataRole.UserRole + 1, fold(app.name))
            item.setToolTip(f"{_KIND_LABEL[app.kind]}\n{app.exe or app.target or app.app_id}")
            self.list.addItem(item)
        self._filter(self.search.text())
        self.search.setFocus()

    # --- búsqueda y selección -------------------------------------------
    def _filter(self, text: str) -> None:
        needle = fold(text.strip())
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
