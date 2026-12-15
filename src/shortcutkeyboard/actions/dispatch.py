"""Punto de entrada único para ejecutar cualquier acción."""

from __future__ import annotations

import logging

from shortcutkeyboard.actions import launch, simple
from shortcutkeyboard.actions.simple import Report
from shortcutkeyboard.config.models import (
    Action,
    CommandAction,
    LaunchAction,
    TextAction,
    UrlAction,
)

log = logging.getLogger(__name__)


def _log_report(title: str, message: str) -> None:
    log.warning("%s: %s", title, message)


def execute(action: Action, report: Report = _log_report) -> None:
    """Ejecuta la acción. Lanza excepción si falla al arrancar; los errores
    posteriores (p. ej. un comando que termina mal) se avisan con `report`."""
    match action:
        case LaunchAction():
            launch.run(action)
        case UrlAction():
            simple.run_url(action)
        case TextAction():
            simple.run_text(action)
        case CommandAction():
            simple.run_command(action, report)
        case _:
            raise ValueError(f"Acción no soportada: {action!r}")
