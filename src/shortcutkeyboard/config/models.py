"""Modelo de la configuración (lo que se guarda en config.json)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar
from urllib.parse import urlparse

from shortcutkeyboard.core.parser import Combo, HotkeyParseError, parse

CONFIG_VERSION = 1


class ConfigError(ValueError):
    pass


def _required_str(d: dict[str, Any], key: str, kind: str) -> str:
    value = d.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"La acción '{kind}' necesita '{key}'")
    return value


def _short(text: str, n: int = 60) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1] + "…"


@dataclass
class LaunchAction:
    """Abre un programa, un archivo o una app de la Store (target "shell:AppsFolder\\...")."""

    TYPE: ClassVar[str] = "launch"
    LABEL: ClassVar[str] = "Abrir programa"

    target: str
    args: str = ""
    cwd: str = ""  # vacío = carpeta del ejecutable
    focus_existing: bool = True  # si ya está abierta, traer su ventana al frente

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"type": self.TYPE, "target": self.target}
        if self.args:
            d["args"] = self.args
        if self.cwd:
            d["cwd"] = self.cwd
        d["focus_existing"] = self.focus_existing
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> LaunchAction:
        return cls(
            target=_required_str(d, "target", cls.TYPE),
            args=str(d.get("args", "")),
            cwd=str(d.get("cwd", "")),
            focus_existing=bool(d.get("focus_existing", True)),
        )

    def describe(self) -> str:
        return self.target


@dataclass
class UrlAction:
    """Abre una dirección en el navegador predeterminado."""

    TYPE: ClassVar[str] = "url"
    LABEL: ClassVar[str] = "Abrir web"

    url: str

    def __post_init__(self) -> None:
        self.url = normalize_url(self.url)

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.TYPE, "url": self.url}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> UrlAction:
        return cls(url=_required_str(d, "url", cls.TYPE))

    def describe(self) -> str:
        return self.url


def normalize_url(url: str) -> str:
    """Añade https:// si falta (p. ej. "claude.ai" → "https://claude.ai")."""
    url = url.strip()
    if not url:
        raise ConfigError("La URL está vacía")
    scheme = urlparse(url).scheme
    # Una letra sola es una unidad de disco (C:\...), no un esquema.
    if not scheme or len(scheme) == 1 or "://" not in url and scheme not in ("mailto", "tel"):
        url = "https://" + url
    return url


TEXT_MODES = ("paste", "type")


@dataclass
class TextAction:
    """Escribe un texto en la ventana activa.

    mode "paste": lo pone en el portapapeles y pulsa Ctrl+V (rápido; restaura el portapapeles).
    mode "type": lo teclea carácter a carácter (para sitios donde no se puede pegar).
    """

    TYPE: ClassVar[str] = "text"
    LABEL: ClassVar[str] = "Escribir texto"

    text: str
    mode: str = "paste"

    def __post_init__(self) -> None:
        if self.mode not in TEXT_MODES:
            raise ConfigError(f"Modo de texto desconocido: '{self.mode}' (usa 'paste' o 'type')")

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.TYPE, "text": self.text, "mode": self.mode}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> TextAction:
        text = d.get("text")
        if not isinstance(text, str) or text == "":
            raise ConfigError("La acción 'text' necesita 'text'")
        return cls(text=text, mode=str(d.get("mode", "paste")))

    def describe(self) -> str:
        return f"«{_short(self.text)}»"


@dataclass
class CommandAction:
    """Ejecuta una línea de comandos (cmd.exe).

    show_window=False: se ejecuta oculto y avisa si termina con error.
    show_window=True: abre una consola que se queda abierta para ver la salida.
    """

    TYPE: ClassVar[str] = "command"
    LABEL: ClassVar[str] = "Ejecutar comando"

    command: str
    cwd: str = ""
    show_window: bool = False

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"type": self.TYPE, "command": self.command}
        if self.cwd:
            d["cwd"] = self.cwd
        d["show_window"] = self.show_window
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> CommandAction:
        return cls(
            command=_required_str(d, "command", cls.TYPE),
            cwd=str(d.get("cwd", "")),
            show_window=bool(d.get("show_window", False)),
        )

    def describe(self) -> str:
        return f"> {_short(self.command)}"


Action = LaunchAction | UrlAction | TextAction | CommandAction

ACTION_TYPES: dict[str, type[Action]] = {
    cls.TYPE: cls for cls in (LaunchAction, UrlAction, TextAction, CommandAction)
}


def action_from_dict(d: dict[str, Any]) -> Action:
    if not isinstance(d, dict):
        raise ConfigError("'action' debe ser un objeto")
    kind = d.get("type", "launch")
    cls = ACTION_TYPES.get(kind)
    if cls is None:
        valid = ", ".join(ACTION_TYPES)
        raise ConfigError(f"Tipo de acción desconocido: '{kind}' (válidos: {valid})")
    return cls.from_dict(d)


@dataclass
class Hotkey:
    name: str
    keys: str
    action: Action
    enabled: bool = True

    def combo(self) -> Combo:
        return parse(self.keys)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "keys": self.keys,
            "enabled": self.enabled,
            "action": self.action.to_dict(),
        }


@dataclass
class Config:
    hotkeys: list[Hotkey] = field(default_factory=list)
    version: int = CONFIG_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {"version": self.version, "hotkeys": [h.to_dict() for h in self.hotkeys]}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Config:
        if not isinstance(d, dict):
            raise ConfigError("La configuración debe ser un objeto JSON")
        raw = d.get("hotkeys", [])
        if not isinstance(raw, list):
            raise ConfigError("'hotkeys' debe ser una lista")
        hotkeys = []
        for i, h in enumerate(raw, start=1):
            try:
                if not isinstance(h, dict):
                    raise ConfigError("debe ser un objeto")
                keys = str(h.get("keys", ""))
                parse(keys)  # valida
                hotkeys.append(
                    Hotkey(
                        name=str(h.get("name", "") or keys),
                        keys=keys,
                        action=action_from_dict(h.get("action") or {}),
                        enabled=bool(h.get("enabled", True)),
                    )
                )
            except (ConfigError, HotkeyParseError) as e:
                raise ConfigError(f"Atajo #{i}: {e}") from e
        return cls(hotkeys=hotkeys, version=int(d.get("version", CONFIG_VERSION)))

    def conflicts(self) -> list[tuple[Hotkey, Hotkey]]:
        """Pares de atajos activos que usan la misma combinación."""
        seen: dict[Combo, Hotkey] = {}
        out = []
        for h in self.hotkeys:
            if not h.enabled:
                continue
            c = h.combo()
            if c in seen:
                out.append((seen[c], h))
            else:
                seen[c] = h
        return out


def default_config() -> Config:
    """Configuración inicial: Claude, VS Code y OBS."""
    return Config(
        hotkeys=[
            Hotkey(
                name="Claude",
                keys="ctrl+alt+shift+c",
                action=LaunchAction(target="shell:AppsFolder\\Claude_pzs8sxrjxfjjc!Claude"),
            ),
            Hotkey(
                name="VS Code",
                keys="ctrl+alt+shift+v",
                action=LaunchAction(
                    target="%LOCALAPPDATA%\\Programs\\Microsoft VS Code\\Code.exe"
                ),
            ),
            Hotkey(
                name="OBS Studio",
                keys="ctrl+alt+shift+o",
                action=LaunchAction(target="C:\\Program Files\\obs-studio\\bin\\64bit\\obs64.exe"),
            ),
        ]
    )
