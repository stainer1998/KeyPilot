"""Modelo de la tabla de atajos y proxy de búsqueda/ordenación.

El modelo trabaja sobre la COPIA de la configuración que edita la ventana: nada se
guarda hasta "Guardar cambios". Cualquier modificación emite `changed`.
Con el proxy activo, las acciones deben convertir índices con `mapToSource`
(lo hace `ShortcutsPage._source_row`).
"""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt, Signal

from keypilot.config.models import Hotkey
from keypilot.ui import action_icons
from keypilot.ui.search import fold

COL_ACTIVE, COL_NAME, COL_KEYS, COL_TYPE, COL_DETAIL = range(5)
HEADERS = ["Activo", "Nombre", "Atajo", "Tipo", "Detalle"]

HotkeyRole = Qt.ItemDataRole.UserRole + 1  # el objeto Hotkey
SortRole = Qt.ItemDataRole.UserRole + 2
FilterRole = Qt.ItemDataRole.UserRole + 3
EnabledRole = Qt.ItemDataRole.UserRole + 4


class ShortcutTableModel(QAbstractTableModel):
    changed = Signal()  # cualquier cambio en los datos (para "Cambios sin guardar" e indicadores)

    def __init__(self, hotkeys: list[Hotkey], parent=None):
        super().__init__(parent)
        self._hotkeys = hotkeys  # lista de la copia de trabajo: se modifica en el sitio

    # --- lectura ----------------------------------------------------------
    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._hotkeys)

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(HEADERS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return HEADERS[section]
        return None

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        h = self._hotkeys[index.row()]
        col = index.column()

        if role == HotkeyRole:
            return h
        if role == EnabledRole:
            return h.enabled
        if role == FilterRole:
            return fold(" ".join([h.name, h.keys, h.action.LABEL, h.action.describe()]))
        if role == SortRole:
            if col == COL_ACTIVE:
                return int(h.enabled)
            return fold(self.data(index, Qt.ItemDataRole.DisplayRole) or "")

        if role == Qt.ItemDataRole.DisplayRole:
            return {
                COL_ACTIVE: "",
                COL_NAME: h.name,
                COL_KEYS: h.keys,
                COL_TYPE: h.action.LABEL,
                COL_DETAIL: h.action.describe(),
            }[col]
        if role == Qt.ItemDataRole.AccessibleTextRole:
            if col == COL_ACTIVE:
                return "Activo" if h.enabled else "Inactivo"
            return self.data(index, Qt.ItemDataRole.DisplayRole)
        if role == Qt.ItemDataRole.ToolTipRole:
            if col == COL_DETAIL:
                return h.action.describe()
            if col == COL_ACTIVE:
                return "Activo: pulsa para desactivar" if h.enabled else "Inactivo: pulsa para activar"
            if col == COL_NAME:
                return h.name
        if role == Qt.ItemDataRole.DecorationRole:
            if col == COL_NAME:
                return action_icons.target_icon(h.action)
            if col == COL_TYPE:
                return action_icons.type_icon(h.action)
        return None

    def flags(self, index: QModelIndex):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    def setData(self, index: QModelIndex, value, role=EnabledRole) -> bool:  # noqa: N802
        if role == EnabledRole and index.isValid():
            self.set_enabled(index.row(), bool(value))
            return True
        return False

    # --- operaciones (filas del MODELO ORIGEN) -----------------------------
    def hotkeys(self) -> list[Hotkey]:
        return self._hotkeys

    def hotkey_at(self, row: int) -> Hotkey:
        return self._hotkeys[row]

    def counts(self) -> tuple[int, int, int]:
        total = len(self._hotkeys)
        active = sum(1 for h in self._hotkeys if h.enabled)
        return total, active, total - active

    def add(self, hotkey: Hotkey) -> int:
        row = len(self._hotkeys)
        self.beginInsertRows(QModelIndex(), row, row)
        self._hotkeys.append(hotkey)
        self.endInsertRows()
        self.changed.emit()
        return row

    def replace(self, row: int, hotkey: Hotkey) -> None:
        self._hotkeys[row] = hotkey
        self.dataChanged.emit(self.index(row, 0), self.index(row, len(HEADERS) - 1))
        self.changed.emit()

    def remove(self, row: int) -> Hotkey:
        self.beginRemoveRows(QModelIndex(), row, row)
        removed = self._hotkeys.pop(row)
        self.endRemoveRows()
        self.changed.emit()
        return removed

    def set_enabled(self, row: int, enabled: bool) -> None:
        h = self._hotkeys[row]
        if h.enabled == enabled:
            return
        h.enabled = enabled
        self.dataChanged.emit(self.index(row, COL_ACTIVE), self.index(row, COL_ACTIVE))
        self.changed.emit()

    def refresh(self) -> None:
        """Repinta todo (p. ej. tras cambiar de tema, para re-teñir iconos genéricos)."""
        if self._hotkeys:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self._hotkeys) - 1, len(HEADERS) - 1))


class ShortcutFilterProxy(QSortFilterProxyModel):
    """Filtra por nombre, combinación, tipo y detalle (sin tildes ni mayúsculas) y ordena.
    No modifica los datos originales."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._needle = ""
        self.setSortRole(SortRole)
        self.setDynamicSortFilter(True)

    def set_search(self, text: str) -> None:
        if hasattr(self, "beginFilterChange"):  # Qt ≥ 6.10
            self.beginFilterChange()
            self._needle = fold(text.strip())
            self.endFilterChange(QSortFilterProxyModel.Direction.Rows)
        else:
            self._needle = fold(text.strip())
            self.invalidateFilter()

    def search(self) -> str:
        return self._needle

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:  # noqa: N802
        if not self._needle:
            return True
        index = self.sourceModel().index(source_row, 0, source_parent)
        return self._needle in (self.sourceModel().data(index, FilterRole) or "")
