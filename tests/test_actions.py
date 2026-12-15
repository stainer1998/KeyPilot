import threading

import pytest

from shortcutkeyboard.actions.simple import (
    CREATE_NEW_CONSOLE,
    CREATE_NO_WINDOW,
    command_line,
    run_command,
)
from shortcutkeyboard.config.models import (
    CommandAction,
    Config,
    ConfigError,
    Hotkey,
    LaunchAction,
    TextAction,
    UrlAction,
    action_from_dict,
)
from shortcutkeyboard.core import input as kb


# --- modelo --------------------------------------------------------------
@pytest.mark.parametrize(
    "action",
    [
        LaunchAction("C:\\a.exe", args="-x", cwd="C:\\", focus_existing=False),
        UrlAction("https://claude.ai"),
        TextAction("Hola\nmundo 👋", mode="type"),
        CommandAction("git pull", cwd="C:\\repo", show_window=True),
    ],
)
def test_action_roundtrip(action):
    cfg = Config([Hotkey("x", "ctrl+alt+x", action)])
    assert Config.from_dict(cfg.to_dict()).hotkeys[0].action == action


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("claude.ai", "https://claude.ai"),
        ("  https://claude.ai/new ", "https://claude.ai/new"),
        ("http://localhost:3000", "http://localhost:3000"),
        ("localhost:3000", "https://localhost:3000"),
        ("mailto:yo@ejemplo.com", "mailto:yo@ejemplo.com"),
    ],
)
def test_url_normalization(raw, expected):
    assert UrlAction(raw).url == expected


@pytest.mark.parametrize(
    "d, msg",
    [
        ({"type": "magia"}, "desconocido"),
        ({"type": "url"}, "'url'"),
        ({"type": "text", "text": ""}, "'text'"),
        ({"type": "text", "text": "a", "mode": "gritar"}, "Modo"),
        ({"type": "command", "command": "  "}, "'command'"),
    ],
)
def test_invalid_actions(d, msg):
    with pytest.raises(ConfigError, match=msg):
        action_from_dict(d)


def test_describe():
    assert TextAction("línea uno\nlínea dos").describe() == "«línea uno línea dos»"
    assert CommandAction("git pull").describe() == "> git pull"


# --- comandos ------------------------------------------------------------
def test_command_line():
    assert command_line(CommandAction('echo "hola"')) == ('cmd.exe /s /c "echo "hola""', CREATE_NO_WINDOW)
    assert command_line(CommandAction("dir", show_window=True))[1] == CREATE_NEW_CONSOLE


def _run_and_collect(action, timeout=10):
    reports, done = [], threading.Event()

    def report(title, msg):
        reports.append((title, msg))
        done.set()

    run_command(action, report)
    done.wait(timeout)
    return reports


def test_hidden_command_failure_is_reported(tmp_path):
    reports = _run_and_collect(CommandAction("echo algo salió mal & exit 3", cwd=str(tmp_path)))
    assert len(reports) == 1
    assert "3" in reports[0][0] and "algo salió mal" in reports[0][1]


def test_hidden_command_success_runs_in_cwd(tmp_path):
    out = tmp_path / "ok.txt"
    reports = _run_and_collect(CommandAction('echo hecho> "ok.txt"', cwd=str(tmp_path)), timeout=3)
    assert reports == []
    assert out.read_text().strip() == "hecho"


def test_command_bad_cwd():
    with pytest.raises(FileNotFoundError):
        run_command(CommandAction("dir", cwd="C:\\no\\existe\\xyz"), lambda t, m: None)


# --- teclado y portapapeles ---------------------------------------------
def test_text_to_inputs():
    assert len(kb.text_to_inputs("ab")) == 4  # 2 caracteres × (bajar + subir)
    newline = kb.text_to_inputs("\r\n")
    assert len(newline) == 2 and newline[0].ki.wVk == kb.VK_RETURN
    emoji = kb.text_to_inputs("👋")  # par sustituto UTF-16 → 2 unidades
    assert len(emoji) == 4 and emoji[0].ki.dwFlags & kb.KEYEVENTF_UNICODE


def test_input_struct_size():
    import ctypes

    assert ctypes.sizeof(kb.INPUT) == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)


@pytest.fixture
def saved_clipboard():
    previous = kb.get_clipboard_text()
    yield
    if previous is not None:
        kb.set_clipboard_text(previous)


def test_clipboard_roundtrip(saved_clipboard):
    kb.set_clipboard_text("prueba ñ 👋\nlínea 2")
    assert kb.get_clipboard_text() == "prueba ñ 👋\nlínea 2"
