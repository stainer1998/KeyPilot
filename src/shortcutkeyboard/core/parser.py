"""Convierte textos como "ctrl+alt+c" en modificadores y virtual-key codes de Windows."""

from __future__ import annotations

from dataclasses import dataclass

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008

# Orden canónico al volver a convertir a texto.
_MOD_ORDER = [("ctrl", MOD_CONTROL), ("alt", MOD_ALT), ("shift", MOD_SHIFT), ("win", MOD_WIN)]

_MODIFIER_ALIASES = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "meta": MOD_WIN,
}

_NAMED_KEYS = {
    "space": 0x20,
    "enter": 0x0D,
    "return": 0x0D,
    "tab": 0x09,
    "esc": 0x1B,
    "escape": 0x1B,
    "backspace": 0x08,
    "delete": 0x2E,
    "del": 0x2E,
    "insert": 0x2D,
    "ins": 0x2D,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pgup": 0x21,
    "pagedown": 0x22,
    "pgdown": 0x22,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "pause": 0x13,
    "print": 0x2C,
    "printscreen": 0x2C,
    **{f"num{i}": 0x60 + i for i in range(10)},
}

# Nombre canónico de cada tecla con nombre (el primero que aparece en el dict).
_CANONICAL_NAME: dict[int, str] = {}
for _name, _vk in _NAMED_KEYS.items():
    _CANONICAL_NAME.setdefault(_vk, _name)


class HotkeyParseError(ValueError):
    pass


@dataclass(frozen=True)
class Combo:
    modifiers: int
    vk: int
    key: str  # nombre canónico de la tecla principal

    def __str__(self) -> str:
        mods = [name for name, flag in _MOD_ORDER if self.modifiers & flag]
        return "+".join([*mods, self.key])


def _parse_key(token: str) -> tuple[int, str]:
    if len(token) == 1 and (token.isascii() and token.isalnum()):
        return ord(token.upper()), token
    if token.startswith("f") and token[1:].isdigit():
        n = int(token[1:])
        if 1 <= n <= 24:
            return 0x6F + n, token
    if token in _NAMED_KEYS:
        vk = _NAMED_KEYS[token]
        return vk, _CANONICAL_NAME[vk]
    raise HotkeyParseError(f"Tecla desconocida: '{token}'")


def parse(text: str) -> Combo:
    """Parsea "ctrl+alt+c". Lanza HotkeyParseError si no es válido."""
    if not text or not text.strip():
        raise HotkeyParseError("El atajo está vacío")
    tokens = [t.strip().lower() for t in text.split("+")]
    if any(not t for t in tokens):
        raise HotkeyParseError(f"Atajo mal formado: '{text}'")

    modifiers = 0
    keys: list[str] = []
    for t in tokens:
        if t in _MODIFIER_ALIASES:
            modifiers |= _MODIFIER_ALIASES[t]
        else:
            keys.append(t)

    if len(keys) != 1:
        raise HotkeyParseError(f"El atajo debe tener exactamente una tecla principal: '{text}'")

    vk, key = _parse_key(keys[0])
    is_function_key = 0x70 <= vk <= 0x87
    if modifiers == 0 and not is_function_key:
        raise HotkeyParseError(
            f"'{text}' necesita al menos un modificador (ctrl, alt, shift o win)"
        )
    return Combo(modifiers, vk, key)
