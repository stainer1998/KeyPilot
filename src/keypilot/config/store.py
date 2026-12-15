"""Carga y guarda config.json en %APPDATA%\\KeyPilot."""

from __future__ import annotations

import json
import logging
import os
import shutil
from pathlib import Path

from keypilot import APP_NAME, LEGACY_APP_NAME
from keypilot.config.models import Config, ConfigError, default_config

log = logging.getLogger(__name__)


def _appdata() -> Path:
    return Path(os.environ.get("APPDATA") or str(Path.home()))


def app_dir() -> Path:
    d = _appdata() / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def migrate_legacy_config(base: Path | None = None) -> bool:
    """Copia el config.json de la versión anterior (%APPDATA%\\shortcutkeyboard) si
    todavía no hay uno de KeyPilot. La carpeta antigua no se toca. True si copió."""
    base = base or _appdata()
    old = base / LEGACY_APP_NAME / "config.json"
    new = base / APP_NAME / "config.json"
    if new.exists() or not old.exists():
        return False
    new.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(old, new)
    log.info("Configuración migrada de %s a %s", old, new)
    return True


def config_path() -> Path:
    return app_dir() / "config.json"


def load(path: Path | None = None) -> Config:
    """Lee la configuración. Si no existe, crea una con los valores por defecto."""
    path = path or config_path()
    if not path.exists():
        cfg = default_config()
        save(cfg, path)
        return cfg
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ConfigError(f"JSON inválido en {path.name} (línea {e.lineno}): {e.msg}") from e
    return Config.from_dict(data)


def save(cfg: Config, path: Path | None = None) -> None:
    """Guarda de forma atómica (archivo temporal + reemplazo)."""
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
