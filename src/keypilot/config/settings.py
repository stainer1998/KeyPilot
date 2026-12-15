"""Preferencias de la aplicación en %APPDATA%\\KeyPilot\\settings.json.

Separado de config.json (los atajos) a propósito: el formato de config.json no cambia.
Si el archivo falta o está dañado se usan los valores por defecto, sin errores.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from keypilot.config import store

log = logging.getLogger(__name__)

THEMES = ("dark", "light", "system")


@dataclass
class AppSettings:
    theme: str = "dark"  # tema oscuro corporativo por defecto
    startup_notification: bool = True  # globo "N atajos activos" al arrancar

    def __post_init__(self) -> None:
        if self.theme not in THEMES:
            self.theme = "dark"
        self.startup_notification = bool(self.startup_notification)


def settings_path() -> Path:
    return store.app_dir() / "settings.json"


def load(path: Path | None = None) -> AppSettings:
    path = path or settings_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return AppSettings()
    except (OSError, ValueError) as e:
        log.warning("settings.json no válido (%s); se usan los valores por defecto", e)
        return AppSettings()
    if not isinstance(data, dict):
        return AppSettings()
    known = {f.name for f in fields(AppSettings)}
    return AppSettings(**{k: v for k, v in data.items() if k in known})


def save(settings: AppSettings, path: Path | None = None) -> None:
    path = path or settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(asdict(settings), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
