"""Ciclo de la ventana: pausa → guardar / cancelar / X / salir → reanudar, una sola vez."""

import pytest

from keypilot.config import store
from keypilot.config.models import Config, Hotkey, UrlAction
from keypilot.config.settings import AppSettings


def _config():
    return Config(hotkeys=[Hotkey("Web", "ctrl+alt+w", UrlAction("https://example.com"))])


class FakeManager:
    def __init__(self, config, paused=False):
        self.config = config
        self.paused = paused
        self.calls = []

    def pause(self):
        self.paused = True
        self.calls.append("pause")

    def resume(self):
        self.paused = False
        self.calls.append("resume")
        return []

    def apply(self, cfg):
        self.config = cfg
        self.calls.append("apply")
        return []

    def shutdown(self):
        self.calls.append("shutdown")


@pytest.fixture
def env(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from keypilot.core import autostart
    from keypilot.ui.dialogs import messages

    monkeypatch.setattr(autostart, "is_enabled", lambda *a, **k: False)
    prompts = {"confirm": True, "asked": 0, "warned": 0}

    def confirm(*a, **k):
        prompts["asked"] += 1
        return prompts["confirm"]

    monkeypatch.setattr(messages, "confirm", confirm)
    monkeypatch.setattr(messages, "warn", lambda *a, **k: prompts.__setitem__("warned", prompts["warned"] + 1))
    return prompts


def _tray(qapp, paused=False):
    from keypilot.ui.tray import TrayApp

    manager = FakeManager(_config(), paused=paused)
    tray = TrayApp(qapp, AppSettings(), manager=manager)
    tray.app = type("App", (), {"quit": lambda self: None})()  # no cerrar la QApplication de los tests
    return tray, manager


# --- MainWindow ---------------------------------------------------------------
def test_window_works_on_a_copy(env):
    from keypilot.ui.main_window import MainWindow

    cfg = _config()
    w = MainWindow(cfg, AppSettings())
    w.shortcuts.model.set_enabled(0, False)
    assert cfg.hotkeys[0].enabled is True
    assert w.is_dirty()
    w.force_close()


def test_close_with_changes_asks_and_can_keep_editing(env):
    from keypilot.ui.main_window import MainWindow

    w = MainWindow(_config(), AppSettings())
    results = []
    w.finished.connect(lambda saved, cfg: results.append(saved))
    w.show()
    w.shortcuts.model.set_enabled(0, False)

    env["confirm"] = False
    w.close()
    assert env["asked"] == 1 and results == [] and w.isVisible()

    env["confirm"] = True
    w.close()
    assert results == [False]


def test_close_without_changes_does_not_ask(env):
    from keypilot.ui.main_window import MainWindow

    w = MainWindow(_config(), AppSettings())
    results = []
    w.finished.connect(lambda saved, cfg: results.append(saved))
    w.show()
    w.close()
    assert env["asked"] == 0 and results == [False]


def test_save_blocks_on_conflicts(env):
    from keypilot.ui.main_window import MainWindow

    cfg = _config()
    cfg.hotkeys.append(Hotkey("Otra", "ctrl+alt+w", UrlAction("https://example.org")))
    w = MainWindow(cfg, AppSettings())
    results = []
    w.finished.connect(lambda saved, c: results.append(saved))
    w.save()
    assert env["warned"] == 1 and results == []
    w.shortcuts.model.set_enabled(1, False)  # un duplicado inactivo no es conflicto
    w.save()
    assert results == [True]


def test_footer_only_on_shortcuts_page(env):
    from keypilot.ui.main_window import PAGE_ABOUT, PAGE_SETTINGS, PAGE_SHORTCUTS, MainWindow

    w = MainWindow(_config(), AppSettings())
    for page, visible in ((PAGE_SETTINGS, False), (PAGE_ABOUT, False), (PAGE_SHORTCUTS, True)):
        w.set_page(page)
        assert w.footer.isVisibleTo(w) is visible
        assert w.sidebar.buttons[page].isChecked()
    w.force_close()


# --- TrayApp ------------------------------------------------------------------
def test_tray_save_applies_and_resumes(env, qapp):
    tray, manager = _tray(qapp)
    tray.open_window()
    assert manager.paused and not tray.pause_action.isEnabled() and not tray.reload_action.isEnabled()
    tray.open_window()  # segunda vez: trae al frente, no vuelve a pausar
    assert manager.calls == ["pause"]

    tray.window.shortcuts.model.set_enabled(0, False)
    tray.window.save()
    assert tray.window is None
    assert manager.calls == ["pause", "apply", "resume"]
    assert store.load(store.config_path()).hotkeys[0].enabled is False
    assert tray.pause_action.isEnabled() and tray.reload_action.isEnabled()


def test_reload_after_save_does_not_reapply(env, qapp):
    tray, manager = _tray(qapp)
    tray.open_window()
    tray.window.shortcuts.model.set_enabled(0, False)
    tray.window.save()
    tray.reload()  # lo que dispara el watcher al detectar el guardado
    assert manager.calls == ["pause", "apply", "resume"]

    cfg = store.load(store.config_path())  # un cambio real en el archivo sí se aplica
    cfg.hotkeys[0].enabled = True
    store.save(cfg, store.config_path())
    tray.reload()
    assert manager.calls[-1] == "apply"


def test_tray_cancel_resumes_without_saving(env, qapp):
    tray, manager = _tray(qapp)
    tray.open_window()
    tray.window.cancel_btn.click()
    assert manager.calls == ["pause", "resume"]
    assert not store.config_path().exists()


def test_tray_keeps_user_pause(env, qapp):
    tray, manager = _tray(qapp, paused=True)
    tray.open_window()
    tray.window.close()
    assert manager.calls == ["pause"] and manager.paused


def test_tray_quit_with_window_open(env, qapp):
    tray, manager = _tray(qapp)
    tray.open_window()
    tray.window.shortcuts.model.set_enabled(0, False)
    tray.quit()
    assert env["asked"] == 0  # salir no pregunta: descarta
    assert manager.calls == ["pause", "shutdown"]
    assert not store.config_path().exists()
