"""Preferencias de la app (settings.json), separadas de config.json."""

import json

from keypilot.config import settings
from keypilot.config.settings import AppSettings


def test_missing_file_gives_defaults(tmp_path):
    s = settings.load(tmp_path / "settings.json")
    assert s == AppSettings(theme="dark", startup_notification=True)


def test_corrupt_file_gives_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{ no es json", encoding="utf-8")
    assert settings.load(path) == AppSettings()
    path.write_text("[1, 2]", encoding="utf-8")
    assert settings.load(path) == AppSettings()


def test_invalid_values_and_unknown_keys(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"theme": "azul", "otra": 1, "startup_notification": 0}), encoding="utf-8")
    s = settings.load(path)
    assert s.theme == "dark"
    assert s.startup_notification is False


def test_roundtrip(tmp_path):
    path = tmp_path / "sub" / "settings.json"
    settings.save(AppSettings(theme="system", startup_notification=False), path)
    assert settings.load(path) == AppSettings(theme="system", startup_notification=False)
    assert not path.with_suffix(".json.tmp").exists()
