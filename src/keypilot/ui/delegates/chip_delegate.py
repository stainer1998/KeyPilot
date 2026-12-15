"""Columna "Tipo": etiqueta redondeada con icono + nombre del tipo de acción."""

from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QStyledItemDelegate

from keypilot.ui.delegates.base import draw_item_background
from keypilot.ui.themes import tokens as T
from keypilot.ui.themes.theme_manager import tokens, ui_font

PADDING = 8
CHIP_H = 26
ICON = 14


class ChipDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index) -> None:
        draw_item_background(self, painter, option, index)
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        icon = index.data(Qt.ItemDataRole.DecorationRole)
        p = tokens()
        font = ui_font(T.FONT_SIZE_SMALL)
        fm = QFontMetrics(font)
        avail = option.rect.width() - 2 * PADDING
        text_w = min(fm.horizontalAdvance(text), max(0, avail - ICON - 26))
        chip_w = ICON + 6 + text_w + 20
        chip = QRectF(option.rect.left() + PADDING, option.rect.center().y() - CHIP_H / 2 + 1, chip_w, CHIP_H)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(p["border"]), 1))
        painter.setBrush(QColor(p["surface"]))
        painter.drawRoundedRect(chip.adjusted(0.5, 0.5, -0.5, -0.5), CHIP_H / 2, CHIP_H / 2)
        x = int(chip.left()) + 10
        if icon is not None and not icon.isNull():
            icon.paint(painter, QRect(x, int(chip.center().y() - ICON / 2), ICON, ICON))
        painter.setFont(font)
        painter.setPen(QColor(p["text"]))
        text_rect = QRectF(x + ICON + 6, chip.top(), text_w + 2, CHIP_H)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         fm.elidedText(text, Qt.TextElideMode.ElideRight, text_w + 2))
        painter.restore()

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        fm = QFontMetrics(ui_font(T.FONT_SIZE_SMALL))
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        return QSize(fm.horizontalAdvance(text) + ICON + 6 + 20 + 2 * PADDING + 4, CHIP_H + 16)
