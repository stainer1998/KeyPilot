"""Ejecuta la acción 'launch': abre programas, archivos o apps de la Microsoft Store."""

from __future__ import annotations

import logging
import os
import subprocess
from dataclasses import dataclass

from shortcutkeyboard.config.models import LaunchAction

log = logging.getLogger(__name__)

_EXECUTABLE_EXT = (".exe", ".bat", ".cmd", ".com")
_DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


@dataclass(frozen=True)
class LaunchPlan:
    kind: str  # "process" | "shell"
    command: str
    cwd: str | None


def plan(action: LaunchAction) -> LaunchPlan:
    """Decide cómo lanzar la acción (función pura, fácil de testear)."""
    target = os.path.expandvars(action.target.strip().strip('"'))
    cwd = os.path.expandvars(action.cwd) if action.cwd else None

    if target.lower().startswith("shell:"):
        # Apps de la Store / UWP: explorer.exe "shell:AppsFolder\<AppUserModelID>"
        return LaunchPlan("process", f'explorer.exe "{target}"', None)

    if target.lower().endswith(_EXECUTABLE_EXT):
        command = f'"{target}"' + (f" {action.args}" if action.args else "")
        # Por defecto se trabaja en la carpeta del programa (OBS lo necesita).
        return LaunchPlan("process", command, cwd or os.path.dirname(target) or None)

    # Documentos, carpetas, URLs...: que Windows elija con qué abrirlo.
    return LaunchPlan("shell", target, cwd)


def app_identity(action: LaunchAction) -> tuple[str | None, str | None]:
    """Cómo reconocer las ventanas de la app: (ruta del .exe, package family name)."""
    target = os.path.expandvars(action.target.strip().strip('"'))
    prefix = "shell:appsfolder\\"
    if target.lower().startswith(prefix):
        aumid = target[len(prefix):]  # p. ej. Claude_pzs8sxrjxfjjc!Claude
        if "!" in aumid:  # solo las apps de la Store tienen "familia!app"
            return None, aumid.split("!", 1)[0]
        return None, None
    if target.lower().endswith(".exe"):
        return target, None
    return None, None


def run(action: LaunchAction) -> None:
    if action.focus_existing:
        exe, family = app_identity(action)
        if exe or family:
            from shortcutkeyboard.core.windows import focus_app

            if focus_app(exe, family):
                return
    p = plan(action)
    log.info("Lanzando: %s (cwd=%s)", p.command, p.cwd)
    if p.kind == "shell":
        os.startfile(p.command)  # type: ignore[attr-defined]
        return
    if p.cwd and not os.path.isdir(p.cwd):
        raise FileNotFoundError(f"La carpeta de trabajo no existe: {p.cwd}")
    subprocess.Popen(p.command, cwd=p.cwd, creationflags=_DETACHED, close_fds=True)
