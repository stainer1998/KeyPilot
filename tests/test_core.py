import ctypes
import json
import threading
import time

import pytest

from keypilot.actions.launch import plan
from keypilot.config import store
from keypilot.config.models import Config, ConfigError, Hotkey, LaunchAction, default_config
from keypilot.core.listener import Binding, HotkeyListener
from keypilot.core.parser import MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, HotkeyParseError, parse


# --- parser -------------------------------------------------------------
@pytest.mark.parametrize(
    "text, mods, vk, canonical",
    [
        ("ctrl+alt+c", MOD_CONTROL | MOD_ALT, ord("C"), "ctrl+alt+c"),
        ("Shift + Ctrl + V", MOD_CONTROL | MOD_SHIFT, ord("V"), "ctrl+shift+v"),
        ("win+alt+1", MOD_WIN | MOD_ALT, ord("1"), "alt+win+1"),
        ("ctrl+F5", MOD_CONTROL, 0x74, "ctrl+f5"),
        ("f9", 0, 0x78, "f9"),
        ("ctrl+PgUp", MOD_CONTROL, 0x21, "ctrl+pageup"),
        ("meta+space", MOD_WIN, 0x20, "win+space"),
    ],
)
def test_parse_valid(text, mods, vk, canonical):
    c = parse(text)
    assert (c.modifiers, c.vk, str(c)) == (mods, vk, canonical)


@pytest.mark.parametrize("text", ["", "ctrl+", "ctrl+alt", "c", "ctrl+a+b", "ctrl+ñ", "ctrl+f25"])
def test_parse_invalid(text):
    with pytest.raises(HotkeyParseError):
        parse(text)


# --- config -------------------------------------------------------------
def test_default_config_is_empty():
    assert default_config().hotkeys == []


def test_roundtrip(tmp_path):
    path = tmp_path / "config.json"
    cfg = Config(
        hotkeys=[
            Hotkey("VS Code", "ctrl+alt+shift+v", LaunchAction("%LOCALAPPDATA%\\Programs\\Code.exe")),
            Hotkey("Claude", "ctrl+alt+shift+c", LaunchAction("shell:AppsFolder\\Claude_x!Claude"), enabled=False),
        ]
    )
    store.save(cfg, path)
    assert store.load(path) == cfg


def test_load_creates_empty_config(tmp_path):
    path = tmp_path / "config.json"
    cfg = store.load(path)
    assert path.exists()
    assert cfg.hotkeys == []
    assert store.load(path) == cfg  # el archivo vacío creado se vuelve a leer sin errores


def test_invalid_keys_reports_position(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"hotkeys": [{"keys": "ctrl+zz", "action": {"target": "a.exe"}}]}))
    with pytest.raises(ConfigError, match="#1"):
        store.load(path)


def test_invalid_json(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{ no es json")
    with pytest.raises(ConfigError, match="JSON inválido"):
        store.load(path)


def test_conflicts_ignore_disabled():
    a = Hotkey("A", "ctrl+alt+x", LaunchAction("a.exe"))
    b = Hotkey("B", "Alt+Ctrl+X", LaunchAction("b.exe"))
    c = Hotkey("C", "ctrl+alt+x", LaunchAction("c.exe"), enabled=False)
    assert Config([a, b, c]).conflicts() == [(a, b)]


# --- launch -------------------------------------------------------------
def test_plan_store_app():
    p = plan(LaunchAction("shell:AppsFolder\\Claude_pzs8sxrjxfjjc!Claude"))
    assert p.command == 'explorer.exe "shell:AppsFolder\\Claude_pzs8sxrjxfjjc!Claude"'


def test_plan_exe_uses_its_folder_and_expands_vars(monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", "C:\\Users\\x\\AppData\\Local")
    p = plan(LaunchAction("%LOCALAPPDATA%\\Programs\\App\\app.exe", args="--new-window"))
    assert p.kind == "process"
    assert p.command == '"C:\\Users\\x\\AppData\\Local\\Programs\\App\\app.exe" --new-window'
    assert p.cwd == "C:\\Users\\x\\AppData\\Local\\Programs\\App"


def test_plan_document_uses_shell():
    assert plan(LaunchAction("C:\\docs\\notas.txt")).kind == "shell"


# --- listener (pulsaciones simuladas reales) ----------------------------
def _press(*vks):
    user32 = ctypes.windll.user32
    for vk in vks:
        user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        user32.keybd_event(vk, 0, 2, 0)  # KEYEVENTF_KEYUP


def test_listener_fires_on_real_keypress():
    fired = threading.Event()
    # ctrl+alt+shift+f24: combinación que nadie usa
    listener = HotkeyListener([Binding(parse("ctrl+alt+shift+f24"), fired.set, "test")])
    failures = listener.start()
    try:
        assert failures == []
        time.sleep(0.1)
        _press(0x11, 0x12, 0x10, 0x87)  # CTRL, ALT, SHIFT, F24
        assert fired.wait(2), "el atajo no se disparó"
    finally:
        listener.stop()


def test_listener_reports_duplicate_registration():
    combo = parse("ctrl+alt+shift+f23")
    first = HotkeyListener([Binding(combo, lambda: None, "a")])
    second = HotkeyListener([Binding(combo, lambda: None, "b")])
    assert first.start() == []
    try:
        failures = second.start()
        assert len(failures) == 1 and "otra aplicación" in failures[0].reason
    finally:
        second.stop()
        first.stop()


# --- traer al frente ----------------------------------------------------
from keypilot.actions.launch import app_identity  # noqa: E402
from keypilot.core.windows import pick_window  # noqa: E402


def test_app_identity():
    assert app_identity(LaunchAction("shell:AppsFolder\\Claude_pzs8sxrjxfjjc!Claude")) == (
        None,
        "Claude_pzs8sxrjxfjjc",
    )
    assert app_identity(LaunchAction("C:\\x\\obs64.exe")) == ("C:\\x\\obs64.exe", None)
    assert app_identity(LaunchAction("C:\\docs\\a.txt")) == (None, None)


def test_pick_window_cycles():
    # Orden Z: la primera es la de arriba.
    assert pick_window([1, 2, 3], foreground=99) == 1  # la app no está delante: la más reciente
    assert pick_window([1, 2, 3], foreground=1) == 3  # ya está delante: la del fondo
    assert pick_window([1], foreground=1) == 1


def test_focus_existing_roundtrip():
    a = LaunchAction("a.exe", focus_existing=False)
    h = Hotkey("A", "ctrl+alt+a", a)
    assert Config.from_dict(Config([h]).to_dict()).hotkeys[0].action.focus_existing is False
    # Configs antiguas sin el campo: activado por defecto
    old = {"hotkeys": [{"keys": "ctrl+alt+a", "action": {"target": "a.exe"}}]}
    assert Config.from_dict(old).hotkeys[0].action.focus_existing is True


# --- inicio con Windows (en una clave de pruebas, no la real) -----------
def test_autostart_roundtrip():
    from keypilot.core import autostart

    key = r"Software\KeyPilot-tests"
    autostart.disable(key_path=key)
    assert not autostart.is_enabled(key_path=key)
    autostart.enable("cmd", key_path=key)
    assert autostart.is_enabled(key_path=key)
    autostart.disable(key_path=key)
    assert not autostart.is_enabled(key_path=key)
    assert "-m keypilot" in autostart.startup_command()
