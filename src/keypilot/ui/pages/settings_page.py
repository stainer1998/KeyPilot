"""Pantalla "Configuración". Los cambios se aplican y se guardan al momento (settings.json)."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from keypilot.config import settings as app_settings
from keypilot.config import store
from keypilot.config.settings import AppSettings
from keypilot.core import autostart
from keypilot.ui import resources
from keypilot.ui.dialogs import messages
from keypilot.ui.style_util import styled
from keypilot.ui.themes import tokens as T
from keypilot.ui.themes.theme_manager import current, tokens
from keypilot.ui.widgets.toggle_switch import ToggleSwitch

log = logging.getLogger(__name__)

THEME_OPTIONS = [("dark", "Oscuro"), ("light", "Claro"), ("system", "Según el sistema")]


def _card(title: str, description: str = "") -> tuple[QFrame, QVBoxLayout]:
    card = styled(QFrame(), role="card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 16, 20, 16)
    layout.setSpacing(12)
    layout.addWidget(styled(QLabel(title), role="section"))
    if description:
        d = styled(QLabel(description), role="muted")
        d.setWordWrap(True)
        layout.addWidget(d)
    return card, layout


def _switch_row(toggle: ToggleSwitch, title: str, description: str) -> QHBoxLayout:
    texts = QVBoxLayout()
    texts.setSpacing(2)
    label = QLabel(title)
    label.setBuddy(toggle)
    texts.addWidget(label)
    hint = styled(QLabel(description), role="small")
    hint.setWordWrap(True)
    texts.addWidget(hint)
    toggle.setAccessibleName(title)
    row = QHBoxLayout()
    row.setSpacing(16)
    row.addLayout(texts, 1)
    row.addWidget(toggle)
    return row


class SettingsPage(QWidget):
    def __init__(self, settings: AppSettings, settings_path: Path | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("Page")
        self.settings = settings
        self._path = settings_path

        title = styled(QLabel("Configuración"), role="title")
        subtitle = styled(QLabel("Los cambios de esta pantalla se aplican y se guardan al momento."), role="subtitle")

        # --- General ----------------------------------------------------------
        general, gl = _card("General")
        self.autostart = ToggleSwitch()
        self.autostart.setChecked(self._autostart_enabled())
        self.autostart.toggled.connect(self._toggle_autostart)
        gl.addLayout(_switch_row(self.autostart, "Iniciar con Windows",
                                 "KeyPilot se abrirá en la bandeja al iniciar sesión."))
        self.notify = ToggleSwitch()
        self.notify.setChecked(settings.startup_notification)
        self.notify.toggled.connect(self._toggle_notify)
        gl.addLayout(_switch_row(self.notify, "Mostrar aviso al iniciar",
                                 "Notificación con el número de atajos activos al arrancar KeyPilot."))

        # --- Apariencia -------------------------------------------------------
        appearance, al = _card("Apariencia", "Tema de color de la ventana.")
        self.theme_group = QButtonGroup(self)
        radios = QHBoxLayout()
        radios.setSpacing(24)
        self.theme_buttons: dict[str, QRadioButton] = {}
        for value, text in THEME_OPTIONS:
            rb = QRadioButton(text)
            rb.setProperty("theme_value", value)
            self.theme_group.addButton(rb)
            self.theme_buttons[value] = rb
            radios.addWidget(rb)
        radios.addStretch()
        self.theme_buttons.get(settings.theme, self.theme_buttons["dark"]).setChecked(True)
        self.theme_group.buttonToggled.connect(self._on_theme)
        al.addLayout(radios)

        # --- Archivos ---------------------------------------------------------
        files, fl = _card("Archivos", "Dónde guarda KeyPilot tus atajos y su registro de actividad.")
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        self.config_path = store.config_path()
        self.log_path = store.app_dir() / "app.log"
        for row, (label, path) in enumerate((("Atajos", self.config_path), ("Registro", self.log_path))):
            grid.addWidget(styled(QLabel(label), role="muted"), row, 0)
            value = styled(QLabel(str(path)), role="mono")
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            value.setToolTip(str(path))
            grid.addWidget(value, row, 1)
        grid.setColumnStretch(1, 1)
        fl.addLayout(grid)
        self.open_config_btn = QPushButton("Abrir config.json")
        self.open_config_btn.setToolTip("Abrir el archivo de atajos con el editor predeterminado")
        self.open_folder_btn = QPushButton("Abrir carpeta")
        self.open_folder_btn.setToolTip("Abrir la carpeta de datos de KeyPilot en el Explorador")
        self.open_config_btn.clicked.connect(lambda: self._open(self.config_path))
        self.open_folder_btn.clicked.connect(lambda: self._open(store.app_dir()))
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addWidget(self.open_config_btn)
        buttons.addWidget(self.open_folder_btn)
        buttons.addStretch()
        fl.addLayout(buttons)
        note = styled(QLabel("Si editas config.json a mano con esta ventana cerrada, KeyPilot lo recarga solo."), role="small")
        note.setWordWrap(True)
        fl.addWidget(note)

        # --- composición (con scroll para ventanas bajas) ----------------------
        body = QWidget()
        body.setObjectName("Page")
        layout = QVBoxLayout(body)
        m = T.CONTENT_MARGIN
        layout.setContentsMargins(m, m, m, m)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(4)
        for card in (general, appearance, files):
            card.setMaximumWidth(760)
            layout.addWidget(card)
        layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(body)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self._apply_icons()
        if current():
            current().changed.connect(self._apply_icons)

    def showEvent(self, event) -> None:  # noqa: N802
        # El inicio automático también se puede cambiar desde la bandeja.
        self.autostart.blockSignals(True)
        self.autostart.setChecked(self._autostart_enabled())
        self.autostart.blockSignals(False)
        super().showEvent(event)

    # --- acciones ---------------------------------------------------------------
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
            messages.warn(self, "Inicio con Windows", f"No se pudo cambiar el inicio automático:\n{e}")
            self.autostart.blockSignals(True)
            self.autostart.setChecked(not enabled)
            self.autostart.blockSignals(False)

    def _toggle_notify(self, enabled: bool) -> None:
        self.settings.startup_notification = enabled
        self._save()

    def _on_theme(self, button: QRadioButton, checked: bool) -> None:
        if not checked:
            return
        mode = button.property("theme_value")
        self.settings.theme = mode
        if current():
            current().set_mode(mode)
        self._save()

    def _save(self) -> None:
        try:
            app_settings.save(self.settings, self._path)
        except OSError as e:
            log.exception("No se pudo guardar settings.json")
            messages.warn(self, "Configuración", f"No se pudo guardar la configuración:\n{e}")

    def _open(self, path: Path) -> None:
        try:
            os.startfile(str(path))  # type: ignore[attr-defined]
        except OSError as e:
            messages.warn(self, "No se pudo abrir", f"{path}\n\n{e}")

    def _apply_icons(self) -> None:
        p = tokens()
        self.open_config_btn.setIcon(resources.icon("file", p["text"], T.ICON_SM))
        self.open_folder_btn.setIcon(resources.icon("folder", p["text"], T.ICON_SM))
