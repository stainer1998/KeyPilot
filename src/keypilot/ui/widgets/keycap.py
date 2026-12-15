"""Representación visual de combinaciones como teclas: [Ctrl] + [Alt] + [K].

Solo es visual: el formato interno ("ctrl+alt+k") que usa el motor no cambia.
`paint_keycaps` lo comparten el widget `KeycapView` y el delegado de la tabla.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from keypilot.core.parser import HotkeyParseError, parse
from keypilot.ui.themes import tokens as T
from keypilot.ui.themes.theme_manager import mono_font, tokens

_LABELS = {
    "ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win",
    "space": "Espacio", "enter": "Intro", "tab": "Tab", "esc": "Esc",
    "backspace": "Retroceso", "delete": "Supr", "insert": "Insert",
    "home": "Inicio", "end": "Fin", "pageup": "RePág", "pagedown": "AvPág",
    "left": "←", "up": "↑", "right": "→", "down": "↓",
    "pause": "Pausa", "print": "ImpPnt",
}

KEY_HEIGHT = 24
KEY_PAD_X = 7
GAP = 4  # espacio a cada lado del "+"


def key_labels(keys: str) -> list[str]:
    """"ctrl+alt+shift+c" → ["Ctrl", "Alt", "Shift", "C"] (en el orden canónico del motor)."""
    if not keys:
        return []
    try:
        tokens_ = str(parse(keys)).split("+")
    except HotkeyParseError:
        tokens_ = [t.strip().lower() for t in keys.split("+") if t.strip()]
    labels = []
    for t in tokens_:
        if t in _LABELS:
            labels.append(_LABELS[t])
        elif t.startswith("num") and t[3:].isdigit():
            labels.append(f"Num {t[3:]}")
        else:
            labels.append(t.upper())
    return labels


def keycaps_width(labels: list[str], fm: QFontMetrics) -> int:
    if not labels:
        return 0
    plus = fm.horizontalAdvance("+") + 2 * GAP
    return sum(fm.horizontalAdvance(lbl) + 2 * KEY_PAD_X for lbl in labels) + plus * (len(labels) - 1)


def paint_keycaps(painter: QPainter, rect: QRectF, labels: list[str], palette=None) -> None:
    """Dibuja las teclas alineadas a la izquierda y centradas en vertical dentro de `rect`."""
    palette = palette or tokens()
    font = mono_font()
    fm = QFontMetrics(font)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setFont(font)
    x = rect.left()
    y = rect.top() + (rect.height() - KEY_HEIGHT) / 2
    for i, label in enumerate(labels):
        if i:
            painter.setPen(QColor(palette["text_muted"]))
            plus_w = fm.horizontalAdvance("+") + 2 * GAP
            painter.drawText(QRectF(x, y, plus_w, KEY_HEIGHT), Qt.AlignmentFlag.AlignCenter, "+")
            x += plus_w
        w = fm.horizontalAdvance(label) + 2 * KEY_PAD_X
        if x + w > rect.right() + 1:  # no cabe: puntos suspensivos
            painter.setPen(QColor(palette["text_muted"]))
            painter.drawText(QRectF(x, y, 16, KEY_HEIGHT), Qt.AlignmentFlag.AlignCenter, "…")
            break
        key = QRectF(x + 0.5, y + 0.5, w - 1, KEY_HEIGHT - 1)
        painter.setPen(QPen(QColor(palette["border_strong"]), 1))
        painter.setBrush(QColor(palette["surface"]))
        painter.drawRoundedRect(key, T.RADIUS_SM, T.RADIUS_SM)
        # borde inferior algo más marcado: sugiere el volumen de una tecla, sin sombras
        painter.setPen(QPen(QColor(palette["border_strong"]), 2))
        painter.drawLine(QPointF(key.left() + 3, key.bottom()), QPointF(key.right() - 3, key.bottom()))
        painter.setPen(QColor(palette["text"]))
        painter.drawText(key, Qt.AlignmentFlag.AlignCenter, label)
        x += w
    painter.restore()


class KeycapView(QWidget):
    """Muestra una combinación como teclas. Vacío si no hay combinación."""

    def __init__(self, keys: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self._labels: list[str] = []
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.set_keys(keys)

    def set_keys(self, keys: str) -> None:
        self._labels = key_labels(keys)
        self.setAccessibleName(" + ".join(self._labels) or "Sin combinación")
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(keycaps_width(self._labels, QFontMetrics(mono_font())) + 2, KEY_HEIGHT + 4)

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        paint_keycaps(painter, QRectF(self.rect()), self._labels)
        painter.end()
