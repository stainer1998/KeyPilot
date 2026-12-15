"""Lista de aplicaciones instaladas: la misma que "Todas las aplicaciones" del menú Inicio.

Se obtiene de la carpeta virtual shell:AppsFolder, que incluye programas de escritorio
(con la ruta real de su .exe) y apps de la Microsoft Store.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import subprocess
from dataclasses import dataclass

from shortcutkeyboard.config.models import LaunchAction

log = logging.getLogger(__name__)

CREATE_NO_WINDOW = 0x08000000

# Lee Nombre, AppID, .exe de destino y argumentos de cada app del menú Inicio.
_PS_SCRIPT = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$items = (New-Object -ComObject Shell.Application).NameSpace('shell:AppsFolder').Items()
$out = foreach ($i in $items) {
  [pscustomobject]@{
    name   = $i.Name
    id     = $i.Path
    target = $i.ExtendedProperty('System.Link.TargetParsingPath')
    args   = $i.ExtendedProperty('System.Link.Arguments')
  }
}
ConvertTo-Json -InputObject @($out) -Compress
"""

_DOC_EXT = (".html", ".htm", ".chm", ".pdf", ".txt", ".md", ".rtf", ".url")
_UNINSTALL_WORDS = ("uninstall", "desinstalar", "unins000", "uninst.exe")

# Para que la config sea portable entre usuarios: C:\Users\x\AppData\Local → %LOCALAPPDATA%
_ENV_PREFIXES = ("LOCALAPPDATA", "APPDATA", "USERPROFILE")


@dataclass(frozen=True)
class InstalledApp:
    name: str
    app_id: str  # identificador dentro de shell:AppsFolder
    exe: str | None = None  # ruta del .exe si es un programa de escritorio
    args: str = ""
    target: str = ""  # destino del acceso directo (steam://..., services.msc, ::{CLSID}...)

    @property
    def kind(self) -> str:
        if self.exe:
            return "desktop"
        if "!" in self.app_id:
            return "store"
        return "other"  # juegos de Steam, consolas .msc, Panel de control...

    def to_action(self) -> LaunchAction:
        if self.exe:
            return LaunchAction(target=shorten_path(self.exe), args=self.args)
        if self.target and not self.target.startswith("::") and not self.args:
            # steam://..., services.msc...: Windows sabe abrirlos directamente.
            return LaunchAction(target=self.target)
        # Apps de la Store y el resto: cualquier elemento del menú Inicio se abre así.
        return LaunchAction(target=f"shell:AppsFolder\\{self.app_id}")


def shorten_path(path: str) -> str:
    """Sustituye la carpeta del usuario por su variable de entorno."""
    for var in _ENV_PREFIXES:
        base = os.environ.get(var)
        if base and os.path.normcase(path).startswith(os.path.normcase(base.rstrip("\\") + "\\")):
            return f"%{var}%" + path[len(base.rstrip("\\")) :]
    return path


def _is_noise(name: str, target: str) -> bool:
    """Desinstaladores, webs y documentación: no tiene sentido ponerles un atajo."""
    lname, ltarget = name.lower(), target.lower()
    if any(w in lname or w in ltarget for w in _UNINSTALL_WORDS):
        return True
    if os.path.basename(ltarget) == "msiexec.exe":  # casi siempre es un desinstalador
        return True
    if ltarget.startswith(("http://", "https://")):
        return True
    return ltarget.endswith(_DOC_EXT)


def parse_apps(raw: list[dict]) -> list[InstalledApp]:
    """Convierte la salida de PowerShell en la lista final (filtrada, sin duplicados, ordenada)."""
    apps: dict[tuple[str, str], InstalledApp] = {}
    for item in raw:
        name = (item.get("name") or "").strip()
        app_id = (item.get("id") or "").strip()
        target = (item.get("target") or "").strip()
        if not name or not app_id or _is_noise(name, target):
            continue
        exe = target if target.lower().endswith(".exe") else None
        app = InstalledApp(
            name=name, app_id=app_id, exe=exe, args=(item.get("args") or "").strip(), target=target
        )
        apps.setdefault((name.lower(), exe or app_id), app)
    return sorted(apps.values(), key=lambda a: a.name.lower())


def list_installed_apps(timeout: float = 30) -> list[InstalledApp]:
    """Tarda ~1 s: llamar desde un hilo en segundo plano."""
    encoded = base64.b64encode(_PS_SCRIPT.encode("utf-16-le")).decode("ascii")
    proc = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-EncodedCommand", encoded],
        capture_output=True,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise OSError(f"No se pudo obtener la lista de aplicaciones: {err or proc.returncode}")
    data = json.loads(proc.stdout.decode("utf-8-sig") or "[]")
    apps = parse_apps(data if isinstance(data, list) else [data])
    log.info("Aplicaciones instaladas encontradas: %d", len(apps))
    return apps
