"""Captura de combinaciones: graba con QKeySequenceEdit, muestra teclas y valida.

La captura es segura porque mientras la ventana de KeyPilot está abierta el motor está en
pausa (ningún atajo se dispara al pulsarlo aquí).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QHBoxLayout, QKeySequenceEdit, QLabel, QPushButton, QVBoxLayout, QWidget

from keypilot.core.parser import Combo, HotkeyParseError, parse
from keypilot.ui import resources
from keypilot.ui.style_util import set_style_prop
from keypilot.ui.themes.theme_manager import tokens
from keypilot.ui.widgets.keycap import KeycapView

_QT_KEY_NAMES = {"meta": "win", "pgup": "pageup", "pgdown": "pagedown"}


def qt_sequence_to_keys(seq: QKeySequence) -> str:
    """Convierte lo que graba Qt ("Ctrl+Alt+C") a nuestro formato ("ctrl+alt+c")."""
    text = seq.toString(QKeySequence.SequenceFormat.PortableText).split(",")[0].strip()
    if not text:
        return ""
    return "+".join(_QT_KEY_NAMES.get(p.lower(), p.lower()) for p in text.split("+"))


def keys_to_qt_sequence(keys: str) -> QKeySequence:
    reverse = {v: k for k, v in _QT_KEY_NAMES.items()}
    parts = [reverse.get(p, p).capitalize() for p in keys.split("+")]
    return QKeySequence.fromString("+".join(parts), QKeySequence.SequenceFormat.PortableText)


@dataclass(frozen=True)
class Validation:
    level: str  # "empty" | "ok" | "warn" | "error"
    message: str
    keys: str = ""  # forma canónica si es válida
    kind: str = ""  # "format" | "duplicate" | "system" (causa del error/aviso)

    @property
    def blocking(self) -> bool:
        return self.level in ("empty", "error")


def validate_keys(
    keys: str,
    others: dict[Combo, str],
    probe: Callable[[Combo], bool] | None = None,
) -> Validation:
    """Valida formato, duplicados con otros atajos y (si se da `probe`) conflictos del sistema."""
    if not keys:
        return Validation("empty", "Haz clic en el campo y pulsa la combinación.")
    try:
        combo = parse(keys)
    except HotkeyParseError as e:
        return Validation("error", str(e), kind="format")
    if combo in others:
        return Validation("error", f"Ya lo usa el atajo activo «{others[combo]}».", str(combo), "duplicate")
    if probe is not None:
        try:
            free = probe(combo)
        except OSError:
            free = True
        if not free:
            return Validation(
                "warn",
                "Otra aplicación o Windows ya usa esta combinación: puede que no funcione.",
                str(combo),
                "system",
            )
        return Validation("ok", "No se ha detectado ningún conflicto.", str(combo))
    return Validation("ok", "Combinación válida.", str(combo))


_STATUS = {
    "empty": ("info", "text_muted", "status-info"),
    "ok": ("check", "success", "status-ok"),
    "warn": ("alert", "warning", "status-warn"),
    "error": ("error", "danger", "status-err"),
}


class ShortcutInput(QWidget):
    changed = Signal()

    def __init__(
        self,
        others: dict[Combo, str] | None = None,
        probe: Callable[[Combo], bool] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._others = others or {}
        self._probe = probe
        self._validation = Validation("empty", "")

        self.edit = QKeySequenceEdit()
        if hasattr(self.edit, "setMaximumSequenceLength"):
            self.edit.setMaximumSequenceLength(1)
        self.edit.setAccessibleName("Combinación de teclas")
        self.edit.setToolTip("Haz clic y pulsa la combinación (por ejemplo Ctrl+Alt+K)")
        self.clear_btn = QPushButton("Borrar")
        self.clear_btn.setProperty("variant", "ghost")
        self.clear_btn.setIcon(resources.icon("close", tokens()["text_muted"], 16))
        self.clear_btn.setToolTip("Borrar la combinación para grabar otra")
        self.clear_btn.clicked.connect(self.clear)

        self.preview = KeycapView()
        self.status_icon = QLabel()
        self.status_text = QLabel()
        self.status_text.setWordWrap(True)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.edit, 1)
        row.addWidget(self.clear_btn)
        status = QHBoxLayout()
        status.setContentsMargins(0, 0, 0, 0)
        status.setSpacing(6)
        status.addWidget(self.status_icon)
        status.addWidget(self.status_text, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addLayout(row)
        layout.addWidget(self.preview)
        layout.addLayout(status)

        self.edit.keySequenceChanged.connect(self._on_changed)
        self._on_changed()

    # --- API --------------------------------------------------------------
    def keys(self) -> str:
        return qt_sequence_to_keys(self.edit.keySequence())

    def set_keys(self, keys: str) -> None:
        self.edit.setKeySequence(keys_to_qt_sequence(keys) if keys else QKeySequence())
        self._on_changed()

    def clear(self) -> None:
        self.edit.clear()
        self.edit.setFocus()
        self._on_changed()

    def validation(self) -> Validation:
        return self._validation

    # --- interno ------------------------------------------------------------
    def _on_changed(self, *_args) -> None:
        keys = self.keys()
        self._validation = validate_keys(keys, self._others, self._probe)
        self.preview.set_keys(self._validation.keys or keys)
        self.preview.setVisible(bool(keys))
        icon_name, color_token, role = _STATUS[self._validation.level]
        self.status_icon.setPixmap(resources.icon(icon_name, tokens()[color_token], 16).pixmap(16, 16))
        self.status_text.setText(self._validation.message)
        set_style_prop(self.status_text, "role", role)
        set_style_prop(self.edit, "error", self._validation.level == "error", children=True)
        self.changed.emit()
