"""Ventana principal: barra lateral + pantallas (Atajos, Configuración, Acerca de) + pie.

Ciclo de vida (lo gestiona tray.py):
  - Trabaja sobre una COPIA de la configuración: nada se aplica hasta «Guardar cambios».
  - Al cerrarse emite `finished(saved, config)` exactamente una vez.
"""

from __future__ import annotations

import copy
from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from keypilot import APP_NAME
from keypilot.config.models import Config
from keypilot.config.settings import AppSettings
from keypilot.core.parser import Combo
from keypilot.ui import resources
from keypilot.ui.dialogs import messages
from keypilot.ui.pages.about_page import AboutPage
from keypilot.ui.pages.settings_page import SettingsPage
from keypilot.ui.pages.shortcuts_page import ShortcutsPage
from keypilot.ui.style_util import styled
from keypilot.ui.themes import tokens as T
from keypilot.ui.themes.theme_manager import current, tokens
from keypilot.ui.widgets.sidebar import Sidebar

PAUSE_MESSAGE = "Los atajos están en pausa mientras esta ventana está abierta"

PAGE_SHORTCUTS, PAGE_SETTINGS, PAGE_ABOUT = range(3)


class MainWindow(QMainWindow):
    finished = Signal(bool, object)  # (guardado, Config de trabajo)

    def __init__(
        self,
        config: Config,
        settings: AppSettings | None = None,
        probe: Callable[[Combo], bool] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle(APP_NAME)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(*T.WINDOW_SIZE)
        self.setMinimumSize(*T.WINDOW_MIN_SIZE)

        self.config = copy.deepcopy(config)
        self._snapshot = self.config.to_dict()
        self._saved = False
        self._done = False
        self._force = False

        from keypilot.ui.dialogs.app_picker import prefetch

        prefetch()  # la lista de apps instaladas tarda: se carga en segundo plano

        # --- páginas --------------------------------------------------------
        self.shortcuts = ShortcutsPage(self.config, probe=probe)
        self.settings_page = SettingsPage(settings or AppSettings())
        self.about = AboutPage()
        self.pages = QStackedWidget()
        for page in (self.shortcuts, self.settings_page, self.about):
            self.pages.addWidget(page)

        self.sidebar = Sidebar()
        self.sidebar.currentChanged.connect(self.set_page)

        # --- pie: aviso de pausa + guardar/cancelar --------------------------
        self.footer = styled(QFrame(), role="footer")
        self.pause_icon = QLabel()
        self.pause_label = styled(QLabel(PAUSE_MESSAGE), role="muted")
        self.dirty_label = styled(QLabel("Cambios sin guardar"), role="status-warn")
        self.dirty_label.setAccessibleName("Hay cambios sin guardar")
        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.setToolTip("Cerrar sin guardar los cambios")
        self.save_btn = styled(QPushButton("Guardar cambios"), variant="primary")
        self.save_btn.setToolTip("Guardar, aplicar los atajos y cerrar (Ctrl+S)")
        self.save_btn.setShortcut("Ctrl+S")
        self.save_btn.setIconSize(QSize(T.ICON_SM, T.ICON_SM))
        self.cancel_btn.clicked.connect(self.close)
        self.save_btn.clicked.connect(self.save)
        footer = QHBoxLayout(self.footer)
        footer.setContentsMargins(T.CONTENT_MARGIN, 12, T.CONTENT_MARGIN, 12)
        footer.setSpacing(8)
        footer.addWidget(self.pause_icon)
        self.pause_label.setWordWrap(True)
        footer.addWidget(self.pause_label, 1)
        footer.addWidget(self.dirty_label)
        footer.addSpacing(8)
        footer.addWidget(self.cancel_btn)
        footer.addWidget(self.save_btn)

        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        content.addWidget(self.pages, 1)
        content.addWidget(self.footer)

        root = QWidget()
        root.setObjectName("Page")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        layout.addLayout(content, 1)
        self.setCentralWidget(root)

        self.shortcuts.model.changed.connect(self._update_dirty)
        self._apply_icons()
        if current():
            current().changed.connect(self._apply_icons)
        self._update_dirty()
        self.set_page(PAGE_SHORTCUTS)
        self._focused_once = False

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._focused_once:
            # El foco empieza en el contenido (tabla o botón del estado vacío), no en la barra lateral.
            self._focused_once = True
            page = self.shortcuts
            target = page.table if page.content.currentWidget() is page.table else page.empty_btn
            target.setFocus(Qt.FocusReason.OtherFocusReason)

    # --- navegación ---------------------------------------------------------
    def set_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        self.sidebar.set_current(index)
        # Guardar/Cancelar se refieren a los atajos; Configuración se aplica al momento.
        self.footer.setVisible(index == PAGE_SHORTCUTS)

    # --- estado -------------------------------------------------------------
    def is_dirty(self) -> bool:
        return self.config.to_dict() != self._snapshot

    def _update_dirty(self) -> None:
        self.dirty_label.setVisible(self.is_dirty())

    def _apply_icons(self) -> None:
        p = tokens()
        self.pause_icon.setPixmap(resources.icon("pause", p["warning"], T.ICON_SM).pixmap(T.ICON_SM, T.ICON_SM))
        self.save_btn.setIcon(resources.icon("save", p["text_on_primary"], T.ICON_SM))

    # --- cierre -------------------------------------------------------------
    def save(self) -> None:
        conflicts = self.config.conflicts()
        if conflicts:
            lines = "\n".join(f"• «{a.name}» y «{b.name}» → {a.keys}" for a, b in conflicts)
            messages.warn(self, "Atajos repetidos", f"Hay atajos activos con la misma combinación:\n\n{lines}")
            self.set_page(PAGE_SHORTCUTS)
            return
        self._saved = True
        self.close()

    def force_close(self) -> None:
        """Cierra sin preguntar (p. ej. al salir desde la bandeja). Descarta lo no guardado."""
        self._force = True
        self.close()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._done:
            event.accept()
            return
        if not self._saved and not self._force and self.is_dirty():
            if not messages.confirm(
                self,
                "Cambios sin guardar",
                "¿Descartar los cambios?",
                "Descartar",
                "Seguir editando",
                danger=True,
                informative="Los cambios en los atajos se perderán.",
            ):
                event.ignore()
                return
        self._done = True
        event.accept()
        self.finished.emit(self._saved, self.config)
