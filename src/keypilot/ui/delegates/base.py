"""Base de los delegados: pinta el fondo de la celda (alterno/seleccionado según la QSS)
sin el rectángulo punteado de foco de Qt; el foco se ve en el borde de la tabla y la selección."""

from __future__ import annotations

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QStyle, QStyledItemDelegate, QStyleOptionViewItem


def draw_item_background(delegate: QStyledItemDelegate, painter, option, index) -> QStyleOptionViewItem:
    opt = QStyleOptionViewItem(option)
    delegate.initStyleOption(opt, index)
    opt.text = ""
    opt.icon = QIcon()
    opt.features &= ~QStyleOptionViewItem.ViewItemFeature.HasDecoration
    opt.state &= ~QStyle.StateFlag.State_HasFocus
    style = opt.widget.style() if opt.widget else QApplication.style()
    style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
    return opt


class CleanDelegate(QStyledItemDelegate):
    """Delegado estándar (icono + texto con elipsis) sin rectángulo de foco punteado."""

    def initStyleOption(self, option, index) -> None:  # noqa: N802
        super().initStyleOption(option, index)
        option.state &= ~QStyle.StateFlag.State_HasFocus
