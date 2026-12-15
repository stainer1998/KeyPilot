import json
import winreg

from keypilot.config import store
from keypilot.core import autostart


def test_config_copied_from_legacy_folder(tmp_path):
    old = tmp_path / "shortcutkeyboard" / "config.json"
    old.parent.mkdir()
    old.write_text(json.dumps({"hotkeys": []}), encoding="utf-8")

    assert store.migrate_legacy_config(tmp_path) is True
    assert (tmp_path / "KeyPilot" / "config.json").read_text(encoding="utf-8") == old.read_text(encoding="utf-8")
    assert old.exists()  # la carpeta antigua no se toca


def test_existing_keypilot_config_is_not_overwritten(tmp_path):
    for folder, content in (("shortcutkeyboard", "viejo"), ("KeyPilot", "nuevo")):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "config.json").write_text(content, encoding="utf-8")
    assert store.migrate_legacy_config(tmp_path) is False
    assert (tmp_path / "KeyPilot" / "config.json").read_text(encoding="utf-8") == "nuevo"


def test_nothing_to_migrate(tmp_path):
    assert store.migrate_legacy_config(tmp_path) is False


def test_autostart_entry_migrated():
    key = r"Software\KeyPilot-tests-migration"
    try:
        autostart.enable("viejo.exe", key_path=key, name="shortcutkeyboard")
        assert autostart.migrate_legacy(key_path=key) is True
        assert not autostart.is_enabled(key_path=key, name="shortcutkeyboard")
        assert autostart.is_enabled(key_path=key, name="KeyPilot")
        assert autostart.migrate_legacy(key_path=key) is False  # segunda vez: nada que hacer
    finally:
        for name in ("shortcutkeyboard", "KeyPilot"):
            autostart.disable(key_path=key, name=name)
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
        except FileNotFoundError:
            pass
