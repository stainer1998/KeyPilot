"""Ayudas para las variantes de estilo por propiedad dinámica (ver style.qss)."""

from __future__ import annotations

from PySide6.QtWidgets import QWidget


def set_style_prop(widget: QWidget, name: str, value, *, children: bool = False) -> None:
    """Cambia una propiedad usada por la QSS (variant, role, error...) y re-aplica el estilo."""
    if widget.property(name) == value:
        return
    widget.setProperty(name, value)
    targets = [widget, *widget.findChildren(QWidget)] if children else [widget]
    for w in targets:
        w.style().unpolish(w)
        w.style().polish(w)
        w.update()


def styled(widget: QWidget, **props) -> QWidget:
    """Asigna propiedades de estilo al crear un widget: styled(QLabel("Hola"), role="title")."""
    for name, value in props.items():
        widget.setProperty(name, value)
    return widget
