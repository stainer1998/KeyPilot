"""probe_available: comprobación de solo lectura contra el registro de atajos de Windows."""

import sys

import pytest

from keypilot.core.parser import parse

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="solo Windows")

COMBO = "ctrl+alt+shift+win+f9"  # poco probable que lo use otra app


def test_free_combo_is_available_and_left_free():
    from keypilot.core.listener import probe_available

    combo = parse(COMBO)
    assert probe_available(combo)
    assert probe_available(combo)  # la primera comprobación no lo dejó registrado


def test_combo_held_by_listener_is_reported():
    from keypilot.core.listener import Binding, HotkeyListener, probe_available

    combo = parse(COMBO)
    listener = HotkeyListener([Binding(combo, lambda: None, "prueba")])
    assert listener.start() == []
    try:
        assert not probe_available(combo)
    finally:
        listener.stop()
    assert probe_available(combo)
