"""Icono de la app, dibujado con Qt (también se usa para generar el .ico)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap


def make_pixmap(size: int = 64, paused: bool = False) -> QPixmap:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    s = size / 64
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#888888" if paused else "#3b82f6"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(int(4 * s), int(12 * s), int(56 * s), int(40 * s), 8 * s, 8 * s)
    p.setPen(QColor("white"))
    font = QFont("Segoe UI")
    font.setPixelSize(max(8, int(30 * s)))
    font.setBold(True)
    p.setFont(font)
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "II" if paused else "⌘")
    p.end()
    return pix


def make_icon(paused: bool = False) -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64):
        icon.addPixmap(make_pixmap(size, paused))
    return icon
