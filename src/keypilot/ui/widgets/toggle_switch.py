"""Interruptor activo/inactivo de la marca: esmeralda + círculo a la derecha = activo;
gris + círculo a la izquierda = inactivo (el estado se lee por la posición, no solo el color).

`paint_toggle` lo comparten el widget `ToggleSwitch` y el delegado de la tabla.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QWidget

from keypilot.ui.themes.theme_manager import tokens

TRACK_W, TRACK_H = 36, 20


def toggle_rect(cell: QRectF, align_left: bool = True, margin: float = 8) -> QRectF:
    x = cell.left() + margin if align_left else cell.center().x() - TRACK_W / 2
    return QRectF(x, cell.center().y() - TRACK_H / 2, TRACK_W, TRACK_H)


def paint_toggle(
    painter: QPainter, track: QRectF, checked: bool, *, enabled: bool = True,
    focused: bool = False, hovered: bool = False, palette=None,
) -> None:
    p = palette or tokens()
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if checked:
        fill = p["primary_hover"] if hovered else p["primary"]
    else:
        fill = p["border_strong"] if hovered else p["disabled"]
    if not enabled:
        fill = p["border"]
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(fill))
    radius = track.height() / 2
    painter.drawRoundedRect(track, radius, radius)
    knob_d = track.height() - 6
    knob_x = track.right() - 3 - knob_d if checked else track.left() + 3
    painter.setBrush(QColor(p["knob"]))
    painter.drawEllipse(QRectF(knob_x, track.top() + 3, knob_d, knob_d))
    if focused:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(p["accent"]), 2))
        painter.drawRoundedRect(track.adjusted(-3, -3, 3, 3), radius + 3, radius + 3)
    painter.restore()


class ToggleSwitch(QAbstractButton):
    """Interruptor accesible: clic, barra espaciadora, foco visible y nombre accesible."""

    def __init__(self, checked: bool = False, accessible_name: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        if accessible_name:
            self.setAccessibleName(accessible_name)
        self.toggled.connect(self._update_accessible)
        self._update_accessible(checked)

    def _update_accessible(self, checked: bool) -> None:
        self.setAccessibleDescription("Activado" if checked else "Desactivado")
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(TRACK_W + 8, TRACK_H + 8)

    def hitButton(self, pos) -> bool:  # noqa: N802
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        track = QRectF(4, (self.height() - TRACK_H) / 2, TRACK_W, TRACK_H)
        paint_toggle(
            painter, track, self.isChecked(), enabled=self.isEnabled(),
            focused=self.hasFocus(), hovered=self.underMouse(),
        )
        painter.end()

    def enterEvent(self, event) -> None:  # noqa: N802
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.update()
        super().leaveEvent(event)
