"""Iconos para los atajos: el icono real del programa cuando existe y uno genérico si no.

Los iconos reales (QFileIconProvider) se cachean por ruta; los genéricos se tiñen con la
paleta activa a través de `resources.icon` (que tiene su propia caché por color).
"""

from __future__ import annotations

import os

from PySide6.QtCore import QFileInfo
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFileIconProvider

from keypilot.config.models import Action, CommandAction, LaunchAction, TextAction, UrlAction
from keypilot.ui import resources
from keypilot.ui.themes.theme_manager import tokens

_provider: QFileIconProvider | None = None
_file_icons: dict[str, QIcon] = {}


def _system_icon(path: str) -> QIcon | None:
    global _provider
    if path not in _file_icons:
        icon = None
        if os.path.exists(path):
            _provider = _provider or QFileIconProvider()
            icon = _provider.icon(QFileInfo(path))
            if icon.isNull():
                icon = None
        _file_icons[path] = icon
    return _file_icons[path]


def launch_kind(action: LaunchAction) -> str:
    """'program' | 'store' | 'folder' | 'file' — solo para elegir icono."""
    target = os.path.expandvars(action.target.strip().strip('"'))
    low = target.lower()
    if low.startswith("shell:"):
        return "store"
    if low.endswith((".exe", ".bat", ".cmd", ".com", ".lnk")):
        return "program"
    if os.path.isdir(target):
        return "folder"
    return "file"


_GENERIC = {"program": "app", "store": "grid", "folder": "folder", "file": "file"}

# Icono representativo de cada tipo de acción (selector de tipo del diálogo).
TYPE_ICONS = {"launch": "app", "url": "globe", "text": "text", "command": "terminal"}


def type_icon_name(action: Action) -> str:
    match action:
        case LaunchAction():
            return _GENERIC[launch_kind(action)]
        case UrlAction():
            return "globe"
        case TextAction():
            return "text"
        case CommandAction():
            return "terminal"
    return "app"


def type_icon(action: Action) -> QIcon:
    return resources.icon(type_icon_name(action), tokens()["text_muted"], 16)


def target_icon(action: Action) -> QIcon:
    """Icono de la columna Nombre: el real del programa/archivo si se puede, si no genérico."""
    if isinstance(action, LaunchAction) and launch_kind(action) in ("program", "folder", "file"):
        real = _system_icon(os.path.expandvars(action.target.strip().strip('"')))
        if real is not None:
            return real
    return resources.icon(type_icon_name(action), tokens()["text_muted"], 20)
