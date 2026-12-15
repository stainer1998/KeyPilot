"""Carga y guarda config.json en %APPDATA%\\shortcutkeyboard."""

from __future__ import annotations

import json
import os
from pathlib import Path

from shortcutkeyboard import APP_NAME
from shortcutkeyboard.config.models import Config, ConfigError, default_config


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    d = Path(base) / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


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
