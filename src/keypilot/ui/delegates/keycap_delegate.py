"""Columna "Atajo": la combinación dibujada como teclas."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QStyledItemDelegate

from keypilot.ui.delegates.base import draw_item_background
from keypilot.ui.themes.theme_manager import mono_font
from keypilot.ui.widgets.keycap import KEY_HEIGHT, key_labels, keycaps_width, paint_keycaps

PADDING = 8


class KeycapDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index) -> None:
        draw_item_background(self, painter, option, index)
        rect = QRectF(option.rect).adjusted(PADDING, 0, -PADDING, 0)
        paint_keycaps(painter, rect, key_labels(index.data(Qt.ItemDataRole.DisplayRole) or ""))

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        labels = key_labels(index.data(Qt.ItemDataRole.DisplayRole) or "")
        return QSize(keycaps_width(labels, QFontMetrics(mono_font())) + 2 * PADDING + 4, KEY_HEIGHT + 16)
