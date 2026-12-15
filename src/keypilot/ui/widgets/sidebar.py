"""Barra lateral: marca, navegación entre pantallas y versión."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from keypilot import __version__
from keypilot.ui import resources
from keypilot.ui.style_util import styled
from keypilot.ui.themes import tokens as T
from keypilot.ui.themes.theme_manager import current, tokens

# (icono, texto). Solo pantallas con función real (manual de marca, sección 04).
NAV_ITEMS = [("keyboard", "Atajos"), ("settings", "Configuración"), ("info", "Acerca de")]


def _nav_icon(name: str) -> QIcon:
    """Gris en reposo y Cloud White al estar seleccionado (estado On del botón)."""
    p = tokens()
    icon = QIcon()
    for state, color in ((QIcon.State.Off, p["text_muted"]), (QIcon.State.On, p["text"])):
        for dpr in (1.0, 1.5, 2.0):
            pix = resources.render_svg(resources.resource_path("icons", f"{name}.svg"), T.ICON_MD, color, dpr)
            icon.addPixmap(pix, QIcon.Mode.Normal, state)
    return icon


class Sidebar(QFrame):
    currentChanged = Signal(int)  # noqa: N815 (estilo de señales de Qt)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("role", "sidebar")
        self.setFixedWidth(T.SIDEBAR_WIDTH)

        self.logo = QLabel()
        self.logo.setAccessibleName("Logotipo de KeyPilot")
        brand = styled(QLabel("KeyPilot"), role="brand")
        slogan = styled(QLabel("Tu teclado. Tus reglas."), role="slogan")
        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        text_col.addWidget(brand)
        text_col.addWidget(slogan)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_row.addWidget(self.logo)
        brand_row.addLayout(text_col)
        brand_row.addStretch()

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: list[QPushButton] = []
        nav = QVBoxLayout()
        nav.setSpacing(4)
        for i, (icon_name, text) in enumerate(NAV_ITEMS):
            b = styled(QPushButton(text), nav=True)
            b.setCheckable(True)
            b.setIconSize(QSize(T.ICON_MD, T.ICON_MD))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setAccessibleName(f"Ir a {text}")
            b.setProperty("icon_name", icon_name)
            self.group.addButton(b, i)
            self.buttons.append(b)
            nav.addWidget(b)
        self.group.idClicked.connect(self.currentChanged)

        version = styled(QLabel(f"Versión {__version__}"), role="small")
        version.setAccessibleName(f"Versión {__version__}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 24, 16, 16)
        layout.setSpacing(0)
        layout.addLayout(brand_row)
        layout.addSpacing(32)
        layout.addLayout(nav)
        layout.addStretch()
        layout.addWidget(version)

        self.buttons[0].setChecked(True)
        self.refresh_theme()
        if current():
            current().changed.connect(self.refresh_theme)

    def set_current(self, index: int) -> None:
        self.buttons[index].setChecked(True)

    def refresh_theme(self) -> None:
        self.logo.setPixmap(resources.branding_pixmap("isotype", 36, dpr=self.devicePixelRatioF()))
        for b in self.buttons:
            b.setIcon(_nav_icon(b.property("icon_name")))
