"""Sistema de diseño: tokens, QSS, recursos, teclas y validación de combinaciones."""

import re

import pytest

from keypilot.core.parser import parse
from keypilot.ui.themes import tokens as T


@pytest.mark.parametrize("name", ["dark", "light"])
def test_qss_renders_without_unresolved_variables(qapp, name, tmp_path):
    from keypilot.ui.themes.theme_manager import render_qss

    qss = render_qss(T.THEMES[name], str(tmp_path))
    assert not re.search(r"\$[a-z_]", qss)
    assert T.THEMES[name]["primary"] in qss


def test_palettes_share_the_same_tokens():
    assert set(T.DARK) == set(T.LIGHT)
    assert T.DARK["primary"] == "#10B981"
    assert T.DARK["background"] == "#111827"


def test_theme_modes(qapp):
    from keypilot.ui.themes.theme_manager import current, tokens

    theme = current()
    try:
        theme.set_mode("light")
        assert tokens() is T.LIGHT
        theme.set_mode("system")
        assert theme.effective() in ("dark", "light")
        with pytest.raises(ValueError):
            theme.set_mode("azul")
    finally:
        theme.set_mode("dark")


def test_every_icon_and_branding_svg_renders(qapp):
    from keypilot.ui import resources

    for svg in resources.ICONS_DIR.glob("*.svg"):
        assert not resources.icon(svg.stem, "#FFFFFF", 20).isNull(), svg.name
    for svg in resources.BRANDING_DIR.glob("*.svg"):
        assert not resources.branding_pixmap(svg.stem, 32).isNull(), svg.name


def test_app_icon_has_all_sizes(qapp):
    from keypilot.ui import resources

    sizes = {s.width() for s in resources.app_icon().availableSizes()}
    assert {16, 32, 48, 256} <= sizes
    assert not resources.app_icon(paused=True).isNull()


def test_fonts_are_bundled_with_licenses():
    from keypilot.ui import resources

    names = {p.name for p in resources.FONTS_DIR.iterdir()}
    for family in ("Inter", "SpaceGrotesk", "JetBrainsMono"):
        assert any(n.startswith(family) and n.endswith(".ttf") for n in names)
        assert f"{family}-OFL.txt" in names


def test_key_labels():
    from keypilot.ui.widgets.keycap import key_labels

    assert key_labels("shift+ctrl+c") == ["Ctrl", "Shift", "C"]
    assert key_labels("ctrl+alt+space") == ["Ctrl", "Alt", "Espacio"]
    assert key_labels("") == []


def test_qt_sequence_roundtrip(qapp):
    from keypilot.ui.widgets.shortcut_input import keys_to_qt_sequence, qt_sequence_to_keys

    for keys in ("ctrl+alt+c", "ctrl+shift+f5", "alt+space"):
        assert parse(qt_sequence_to_keys(keys_to_qt_sequence(keys))) == parse(keys)


def test_validate_keys():
    from keypilot.ui.widgets.shortcut_input import validate_keys

    others = {parse("ctrl+alt+c"): "Claude"}
    assert validate_keys("", others).kind == "" and validate_keys("", others).level == "empty"

    dup = validate_keys("ctrl+alt+c", others)
    assert dup.blocking and dup.kind == "duplicate" and "Claude" in dup.message

    taken = validate_keys("ctrl+alt+z", others, probe=lambda combo: False)
    assert taken.level == "warn" and not taken.blocking

    ok = validate_keys("ctrl+alt+z", others, probe=lambda combo: True)
    assert ok.level == "ok" and not ok.blocking


def test_fold():
    from keypilot.ui.search import fold

    assert fold("Árbol CANCIÓN") == "arbol cancion"
