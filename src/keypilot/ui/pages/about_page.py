"""Pantalla "Acerca de": marca, versión y tecnologías.

Sin autor, licencia, web ni repositorio: el manual de marca indica que aún no están definidos.
"""

from __future__ import annotations

import platform

from PySide6 import __version__ as PYSIDE_VERSION
from PySide6.QtCore import Qt, qVersion
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from keypilot import APP_NAME, __version__
from keypilot.ui import resources
from keypilot.ui.style_util import styled
from keypilot.ui.themes import tokens as T
from keypilot.ui.themes.theme_manager import current

# Descripción comercial del manual de marca (sección "Descripción comercial propuesta").
DESCRIPTION = (
    "KeyPilot es un gestor de atajos de teclado globales para Windows que permite crear "
    "combinaciones personalizadas para ejecutar acciones y simplificar las tareas cotidianas."
)

FONTS = "Space Grotesk, Inter y JetBrains Mono (SIL Open Font License 1.1)"


class AboutPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Page")

        self.logo = QLabel()
        self.logo.setAccessibleName("Isotipo de KeyPilot")
        name = styled(QLabel(APP_NAME), role="brand-hero")
        slogan = styled(QLabel("Tu teclado. Tus reglas."), role="subtitle")
        version = styled(QLabel(f"Versión {__version__}"), role="chip")
        brand_text = QVBoxLayout()
        brand_text.setSpacing(2)
        brand_text.addWidget(name)
        brand_text.addWidget(slogan)
        brand = QHBoxLayout()
        brand.setSpacing(20)
        brand.addWidget(self.logo)
        brand.addLayout(brand_text)
        brand.addStretch()
        brand.addWidget(version, 0, Qt.AlignmentFlag.AlignTop)

        description = QLabel(DESCRIPTION)
        description.setWordWrap(True)

        tech = styled(QFrame(), role="card")
        tl = QVBoxLayout(tech)
        tl.setContentsMargins(20, 16, 20, 16)
        tl.setSpacing(12)
        tl.addWidget(styled(QLabel("Información técnica"), role="section"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(8)
        rows = [
            ("Versión", __version__),
            ("Sistema", "Windows 10 y 11"),
            ("Python", platform.python_version()),
            ("Interfaz", f"PySide6 {PYSIDE_VERSION} · Qt {qVersion()}"),
            ("Tipografías", FONTS),
        ]
        for i, (label, value) in enumerate(rows):
            grid.addWidget(styled(QLabel(label), role="muted"), i, 0, Qt.AlignmentFlag.AlignTop)
            v = QLabel(value)
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(v, i, 1)
        grid.setColumnStretch(1, 1)
        tl.addLayout(grid)

        body = QWidget()
        body.setObjectName("Page")
        layout = QVBoxLayout(body)
        m = T.CONTENT_MARGIN
        layout.setContentsMargins(m, m, m, m)
        layout.setSpacing(20)
        layout.addWidget(styled(QLabel("Acerca de"), role="title"))
        layout.addSpacing(8)
        layout.addLayout(brand)
        layout.addWidget(description)
        tech.setMaximumWidth(760)
        description.setMaximumWidth(760)
        layout.addWidget(tech)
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

    def _apply_icons(self) -> None:
        self.logo.setPixmap(resources.branding_pixmap("isotype", 72, dpr=self.devicePixelRatioF()))
