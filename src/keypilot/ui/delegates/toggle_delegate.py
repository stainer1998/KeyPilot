"""Columna "Activo": interruptor pintado que cambia el estado con un clic."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QRectF, QSize, Qt
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from keypilot.ui.delegates.base import draw_item_background
from keypilot.ui.models.shortcut_table_model import EnabledRole
from keypilot.ui.widgets.toggle_switch import TRACK_H, TRACK_W, paint_toggle, toggle_rect


class ToggleDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index) -> None:
        draw_item_background(self, painter, option, index)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        paint_toggle(painter, toggle_rect(QRectF(option.rect), margin=12), bool(index.data(EnabledRole)), hovered=hovered)

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(TRACK_W + 32, TRACK_H + 16)

    def editorEvent(self, event, model, option, index) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            hit = toggle_rect(QRectF(option.rect), margin=12).adjusted(-6, -8, 6, 8)
            if hit.contains(event.position()):
                model.setData(index, not bool(index.data(EnabledRole)), EnabledRole)
                return True
        # Evita que el doble clic sobre el interruptor abra el editor del atajo.
        if event.type() == QEvent.Type.MouseButtonDblClick:
            return True
        return False
