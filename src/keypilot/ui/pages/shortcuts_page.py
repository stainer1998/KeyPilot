"""Pantalla "Atajos": encabezado, indicadores, acciones, buscador y tabla."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QModelIndex, QSize, Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QStackedWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from keypilot.actions.dispatch import execute
from keypilot.config.models import Config, TextAction
from keypilot.core.parser import Combo
from keypilot.ui import resources
from keypilot.ui.delegates.base import CleanDelegate
from keypilot.ui.delegates.chip_delegate import ChipDelegate
from keypilot.ui.delegates.keycap_delegate import KeycapDelegate
from keypilot.ui.delegates.toggle_delegate import ToggleDelegate
from keypilot.ui.dialogs import messages
from keypilot.ui.dialogs.shortcut_dialog import ShortcutDialog
from keypilot.ui.models.shortcut_table_model import (
    COL_ACTIVE,
    COL_DETAIL,
    COL_KEYS,
    COL_NAME,
    COL_TYPE,
    ShortcutFilterProxy,
    ShortcutTableModel,
)
from keypilot.ui.style_util import styled
from keypilot.ui.themes import tokens as T
from keypilot.ui.themes.theme_manager import current, tokens


class ShortcutsPage(QWidget):
    # Los errores de "Probar" pueden llegar desde otro hilo (comandos ocultos).
    report_error = Signal(str, str)

    def __init__(self, config: Config, probe: Callable[[Combo], bool] | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("Page")
        self.config = config
        self._probe = probe
        self.report_error.connect(lambda t, m: messages.warn(self, t, m))

        self.model = ShortcutTableModel(config.hotkeys, self)
        self.proxy = ShortcutFilterProxy(self)
        self.proxy.setSourceModel(self.model)

        # --- encabezado ---------------------------------------------------
        self.header_tile = styled(QFrame(), role="header-tile")
        self.header_tile.setFixedSize(56, 56)
        self.header_icon = QLabel()
        self.header_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tile_layout = QVBoxLayout(self.header_tile)
        tile_layout.setContentsMargins(0, 0, 0, 0)
        tile_layout.addWidget(self.header_icon)
        title = styled(QLabel("Gestor de atajos"), role="title")
        subtitle = styled(QLabel("Crea, edita y ejecuta atajos de teclado personalizados."), role="subtitle")
        subtitle.setWordWrap(True)  # en ventanas estrechas pasa a dos líneas en vez de cortarse
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(title)
        titles.addWidget(subtitle)

        self.stat_total = styled(QLabel(), role="chip")
        self.stat_active = styled(QLabel(), role="chip")
        self.stat_inactive = styled(QLabel(), role="chip")
        stats = QHBoxLayout()
        stats.setSpacing(8)
        for s in (self.stat_total, self.stat_active, self.stat_inactive):
            stats.addWidget(s, 0, Qt.AlignmentFlag.AlignVCenter)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(self.header_tile)
        header.addLayout(titles, 1)
        header.addLayout(stats)

        # --- barra de herramientas ------------------------------------------
        self.add_btn = styled(QPushButton("Añadir atajo"), variant="primary")
        self.edit_btn = QPushButton("Editar")
        self.delete_btn = styled(QPushButton("Eliminar"), variant="danger")
        self.test_btn = QPushButton("Probar")
        self.add_btn.setToolTip("Crear un atajo nuevo (Ctrl+N)")
        self.edit_btn.setToolTip("Editar el atajo seleccionado (Intro)")
        self.delete_btn.setToolTip("Eliminar el atajo seleccionado (Supr)")
        self.test_btn.setToolTip("Ejecutar ahora la acción del atajo seleccionado")
        self.add_btn.setShortcut(QKeySequence.StandardKey.New)
        self.add_btn.clicked.connect(self.add)
        self.edit_btn.clicked.connect(self.edit)
        self.delete_btn.clicked.connect(self.delete)
        self.test_btn.clicked.connect(self.test)

        self.search = QLineEdit()
        self.search.setProperty("role", "search")
        self.search.setPlaceholderText("Buscar atajo…")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Buscar por nombre, combinación, tipo o destino")
        self.search.setToolTip("Busca por nombre, combinación, tipo o destino")
        self.search.setMinimumWidth(160)
        self.search.setMaximumWidth(340)
        self._search_action = self.search.addAction(
            resources.icon("search", tokens()["text_muted"], 16), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search.textChanged.connect(self._on_search)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        for b in (self.add_btn, self.edit_btn, self.delete_btn, self.test_btn):
            toolbar.addWidget(b)
        toolbar.addStretch()
        toolbar.addWidget(self.search, 1)

        # --- tabla ----------------------------------------------------------
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setAccessibleName("Tabla de atajos")
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setMouseTracking(True)  # hover del interruptor
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)  # rutas: se ve el principio y el final
        self.table.setIconSize(QSize(T.ICON_MD, T.ICON_MD))
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        self.table.doubleClicked.connect(lambda idx: self.edit() if idx.column() != COL_ACTIVE else None)
        self.table.installEventFilter(self)
        vh = self.table.verticalHeader()
        vh.hide()
        vh.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        vh.setDefaultSectionSize(T.ROW_HEIGHT)

        self.table.setItemDelegateForColumn(COL_ACTIVE, ToggleDelegate(self.table))
        self.table.setItemDelegateForColumn(COL_NAME, CleanDelegate(self.table))
        self.table.setItemDelegateForColumn(COL_KEYS, KeycapDelegate(self.table))
        self.table.setItemDelegateForColumn(COL_TYPE, ChipDelegate(self.table))
        self.table.setItemDelegateForColumn(COL_DETAIL, CleanDelegate(self.table))

        hh = self.table.horizontalHeader()
        hh.setHighlightSections(False)
        hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hh.setSectionResizeMode(COL_DETAIL, QHeaderView.ResizeMode.Stretch)
        hh.setMinimumSectionSize(64)
        for col, width in ((COL_ACTIVE, 84), (COL_NAME, 200), (COL_KEYS, 250), (COL_TYPE, 170)):
            self.table.setColumnWidth(col, width)
        # Sin orden inicial: se respeta el orden de config.json hasta que se pulse un encabezado.
        hh.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        if hasattr(hh, "setSortIndicatorClearable"):
            hh.setSortIndicatorClearable(True)  # tercer clic: vuelve al orden original
        self.table.setSortingEnabled(True)

        # --- estados vacíos -------------------------------------------------
        self.empty = QWidget()
        self.empty_icon = QLabel()
        self.empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_title = styled(QLabel(), role="section")
        self.empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_text = styled(QLabel(), role="subtitle")
        self.empty_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_text.setWordWrap(True)
        self.empty_btn = QPushButton()
        self.empty_btn.clicked.connect(self._empty_action)
        empty_layout = QVBoxLayout(self.empty)
        empty_layout.addStretch()
        empty_layout.addWidget(self.empty_icon)
        empty_layout.addSpacing(8)
        empty_layout.addWidget(self.empty_title)
        empty_layout.addWidget(self.empty_text)
        empty_layout.addSpacing(12)
        empty_layout.addWidget(self.empty_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addStretch()
        self.empty_card = styled(QFrame(), role="card")
        QVBoxLayout(self.empty_card).addWidget(self.empty)

        self.content = QStackedWidget()
        self.content.addWidget(self.table)
        self.content.addWidget(self.empty_card)

        # --- composición ----------------------------------------------------
        layout = QVBoxLayout(self)
        m = T.CONTENT_MARGIN
        layout.setContentsMargins(m, m, m, 16)
        layout.setSpacing(20)
        layout.addLayout(header)
        layout.addLayout(toolbar)
        layout.addWidget(self.content, 1)

        self.model.changed.connect(self._refresh_state)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._update_buttons())
        self.proxy.layoutChanged.connect(self._update_buttons)
        self._apply_icons()
        if current():
            current().changed.connect(self._apply_icons)
        self._refresh_state()

    # --- índices ----------------------------------------------------------------
    def _source_row(self) -> int | None:
        """Fila del MODELO ORIGEN seleccionada (independiente de filtro y orden)."""
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return self.proxy.mapToSource(rows[0]).row()

    def _select_source_row(self, row: int) -> None:
        idx = self.proxy.mapFromSource(self.model.index(row, 0))
        if idx.isValid():
            self.table.selectRow(idx.row())
            self.table.scrollTo(idx)

    def _others(self, exclude_row: int | None = None) -> dict[Combo, str]:
        """Combinaciones de los demás atajos ACTIVOS (para detectar duplicados)."""
        out: dict[Combo, str] = {}
        for i, h in enumerate(self.model.hotkeys()):
            if i != exclude_row and h.enabled:
                out.setdefault(h.combo(), h.name)
        return out

    # --- acciones -----------------------------------------------------------------
    def add(self) -> None:
        dlg = ShortcutDialog(self, others=self._others(), probe=self._probe)
        if dlg.exec():
            row = self.model.add(dlg.result_hotkey())
            if self.proxy.search():
                self.search.clear()  # que el atajo nuevo se vea
            self._select_source_row(row)

    def edit(self) -> None:
        row = self._source_row()
        if row is None:
            return
        dlg = ShortcutDialog(self, self.model.hotkey_at(row), others=self._others(row), probe=self._probe)
        if dlg.exec():
            self.model.replace(row, dlg.result_hotkey())
            self._select_source_row(row)

    def delete(self) -> None:
        row = self._source_row()
        if row is None:
            return
        name = self.model.hotkey_at(row).name
        if messages.confirm(
            self, "Eliminar atajo", f"¿Eliminar el atajo «{name}»?", "Eliminar",
            danger=True, informative="Se borrará al pulsar «Guardar cambios».",
        ):
            self.model.remove(row)

    def test(self) -> None:
        row = self._source_row()
        if row is None:
            return
        h = self.model.hotkey_at(row)
        if isinstance(h.action, TextAction):
            # Escribiría dentro de esta misma ventana: mejor enseñar qué se escribiría.
            messages.info(self, h.name, f"Este atajo escribirá:\n\n{h.action.text}")
            return
        try:
            execute(h.action, self.report_error.emit)
        except Exception as e:  # noqa: BLE001
            messages.warn(self, "Error", f"Falló «{h.name}»:\n{e}")

    def toggle_selected(self) -> None:
        row = self._source_row()
        if row is not None:
            self.model.set_enabled(row, not self.model.hotkey_at(row).enabled)

    # --- estado de la interfaz ---------------------------------------------------
    def _on_search(self, text: str) -> None:
        self.proxy.set_search(text)
        self._refresh_state()

    def _refresh_state(self) -> None:
        total, active, inactive = self.model.counts()
        self.stat_total.setText(f"{total} en total")
        self.stat_active.setText(f"{active} {'activo' if active == 1 else 'activos'}")
        self.stat_inactive.setText(f"{inactive} {'inactivo' if inactive == 1 else 'inactivos'}")
        self.stat_total.setAccessibleName(f"{total} {'atajo' if total == 1 else 'atajos'} en total")

        if total == 0:
            self._show_empty("keyboard", "Aún no tienes atajos",
                             "Crea tu primer atajo para abrir programas, webs, textos o comandos con una combinación de teclas.",
                             "Añadir atajo", "add")
        elif self.proxy.rowCount() == 0:
            self._show_empty("search", "Sin resultados",
                             f"Ningún atajo coincide con «{self.search.text().strip()}».",
                             "Limpiar búsqueda", "clear")
        else:
            self.content.setCurrentWidget(self.table)
        self._update_buttons()

    def _show_empty(self, icon: str, title: str, text: str, button: str, action: str) -> None:
        self.empty_icon.setPixmap(resources.icon(icon, tokens()["text_muted"], 48).pixmap(48, 48))
        self.empty_title.setText(title)
        self.empty_text.setText(text)
        self.empty_btn.setText(button)
        self.empty_btn.setProperty("empty_action", action)
        self.empty_btn.setProperty("variant", "primary" if action == "add" else "secondary")
        self.empty_btn.style().unpolish(self.empty_btn)
        self.empty_btn.style().polish(self.empty_btn)
        self.content.setCurrentWidget(self.empty_card)

    def _empty_action(self) -> None:
        if self.empty_btn.property("empty_action") == "add":
            self.add()
        else:
            self.search.clear()

    def _update_buttons(self) -> None:
        has = self._source_row() is not None and self.content.currentWidget() is self.table
        for b in (self.edit_btn, self.delete_btn, self.test_btn):
            b.setEnabled(has)

    def _apply_icons(self) -> None:
        p = tokens()
        self.header_icon.setPixmap(resources.icon("keyboard", p["primary"], 28).pixmap(28, 28))
        self.add_btn.setIcon(resources.icon("plus", p["text_on_primary"], 18))
        self.edit_btn.setIcon(resources.icon("edit", p["text"], 18))
        self.delete_btn.setIcon(resources.icon("trash", p["danger"], 18))
        self.test_btn.setIcon(resources.icon("play", p["text"], 18))
        self._search_action.setIcon(resources.icon("search", p["text_muted"], 16))
        self.model.refresh()
        if self.content.currentWidget() is self.empty_card:
            self._refresh_state()

    # --- menú contextual y teclado -------------------------------------------------
    def _context_menu(self, pos) -> None:
        index = self.table.indexAt(pos)
        if index.isValid():
            self.table.selectRow(index.row())
        self._open_menu(self.table.viewport().mapToGlobal(pos))

    def _open_menu(self, global_pos) -> None:
        p = tokens()
        menu = QMenu(self)
        row = self._source_row()
        if row is None:
            menu.addAction(resources.icon("plus", p["text"], 16), "Añadir atajo", self.add)
        else:
            h = self.model.hotkey_at(row)
            menu.addAction(resources.icon("edit", p["text"], 16), "Editar", self.edit)
            menu.addAction(resources.icon("play", p["text"], 16), "Probar", self.test)
            menu.addAction(resources.icon("pause" if h.enabled else "check", p["text"], 16),
                           "Desactivar" if h.enabled else "Activar", self.toggle_selected)
            menu.addSeparator()
            menu.addAction(resources.icon("trash", p["danger"], 16), "Eliminar", self.delete)
        menu.exec(global_pos)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if obj is self.table and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Space:
                self.toggle_selected()
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.edit()
                return True
            if key == Qt.Key.Key_Delete:
                self.delete()
                return True
            if key == Qt.Key.Key_Menu:
                idx: QModelIndex = self.table.currentIndex()
                rect = self.table.visualRect(idx) if idx.isValid() else self.table.viewport().rect()
                self._open_menu(self.table.viewport().mapToGlobal(rect.center()))
                return True
        return super().eventFilter(obj, event)
