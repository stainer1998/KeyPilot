"""Mensajes y confirmaciones con botones en español y variantes de la marca.

Los botones estándar de Qt (OK/Cancel/Yes/No) salen en inglés sin traducciones cargadas,
así que todos los diálogos de la app usan estas funciones.
"""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QPushButton, QWidget

from keypilot.ui.style_util import styled


def confirm(
    parent: QWidget | None,
    title: str,
    text: str,
    accept: str,
    reject: str = "Cancelar",
    *,
    danger: bool = False,
    informative: str = "",
) -> bool:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning if danger else QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setText(text)
    if informative:
        box.setInformativeText(informative)
    yes = styled(QPushButton(accept), variant="danger" if danger else "primary")
    no = QPushButton(reject)
    box.addButton(yes, QMessageBox.ButtonRole.AcceptRole)
    box.addButton(no, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(no if danger else yes)  # en acciones destructivas, lo seguro por defecto
    box.setEscapeButton(no)
    box.exec()
    return box.clickedButton() is yes


def warn(parent: QWidget | None, title: str, text: str) -> None:
    _show(parent, QMessageBox.Icon.Warning, title, text)


def info(parent: QWidget | None, title: str, text: str) -> None:
    _show(parent, QMessageBox.Icon.Information, title, text)


def _show(parent, icon, title: str, text: str) -> None:
    box = QMessageBox(parent)
    box.setIcon(icon)
    box.setWindowTitle(title)
    box.setText(text)
    ok = styled(QPushButton("Aceptar"), variant="primary")
    box.addButton(ok, QMessageBox.ButtonRole.AcceptRole)
    box.setDefaultButton(ok)
    box.setEscapeButton(ok)
    box.exec()
