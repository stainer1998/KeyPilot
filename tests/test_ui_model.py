"""Modelo de la tabla, proxy de búsqueda/orden y acciones de la pantalla Atajos."""

import pytest
from PySide6.QtCore import Qt

from keypilot.config.models import Config, Hotkey, LaunchAction, TextAction, UrlAction
from keypilot.ui.models.shortcut_table_model import (
    COL_ACTIVE,
    COL_NAME,
    EnabledRole,
    ShortcutFilterProxy,
    ShortcutTableModel,
)


def _hotkeys():
    return [
        Hotkey("Navegador", "ctrl+alt+b", UrlAction("https://example.com")),
        Hotkey("Árbol de notas", "ctrl+alt+n", LaunchAction(r"C:\Apps\notas.exe")),
        Hotkey("Firma", "ctrl+alt+f", TextAction("Saludos"), enabled=False),
    ]


@pytest.fixture
def model(qapp):
    return ShortcutTableModel(_hotkeys())


@pytest.fixture
def proxy(model):
    p = ShortcutFilterProxy()
    p.setSourceModel(model)
    return p


def test_counts_and_headers(model):
    assert model.counts() == (3, 2, 1)
    assert model.headerData(COL_NAME, Qt.Orientation.Horizontal) == "Nombre"
    assert model.index(0, COL_NAME).data() == "Navegador"


def test_search_ignores_accents_and_case(proxy):
    proxy.set_search("ARBOL")
    assert proxy.rowCount() == 1
    assert proxy.index(0, COL_NAME).data() == "Árbol de notas"


def test_search_matches_keys_type_and_detail(proxy):
    proxy.set_search("ctrl+alt+f")
    assert [proxy.index(r, COL_NAME).data() for r in range(proxy.rowCount())] == ["Firma"]
    proxy.set_search("example.com")
    assert proxy.rowCount() == 1
    proxy.set_search("escribir texto")  # LABEL de TextAction
    assert proxy.rowCount() == 1
    proxy.set_search("")
    assert proxy.rowCount() == 3


def test_sort_maps_back_to_source_row(model, proxy):
    proxy.sort(COL_NAME, Qt.SortOrder.AscendingOrder)
    names = [proxy.index(r, COL_NAME).data() for r in range(3)]
    assert names == ["Árbol de notas", "Firma", "Navegador"]  # orden sin tildes
    src = proxy.mapToSource(proxy.index(0, COL_NAME))
    assert model.hotkey_at(src.row()).name == "Árbol de notas"


def test_toggle_changes_enabled_and_emits(model):
    seen = []
    model.changed.connect(lambda: seen.append(1))
    assert model.setData(model.index(2, COL_ACTIVE), True, EnabledRole)
    assert model.hotkey_at(2).enabled is True
    assert model.counts() == (3, 3, 0)
    model.set_enabled(2, True)  # sin cambio: no emite
    assert seen == [1]


def test_model_edits_the_working_list_in_place(qapp):
    cfg = Config(hotkeys=_hotkeys())
    m = ShortcutTableModel(cfg.hotkeys)
    m.remove(0)
    m.add(Hotkey("Nuevo", "ctrl+alt+x", UrlAction("https://x.org")))
    assert [h.name for h in cfg.hotkeys] == ["Árbol de notas", "Firma", "Nuevo"]


def test_page_delete_uses_source_row_when_sorted(qapp, monkeypatch):
    from keypilot.ui.dialogs import messages
    from keypilot.ui.pages.shortcuts_page import ShortcutsPage

    monkeypatch.setattr(messages, "confirm", lambda *a, **k: True)
    cfg = Config(hotkeys=_hotkeys())
    page = ShortcutsPage(cfg)
    page.table.sortByColumn(COL_NAME, Qt.SortOrder.AscendingOrder)
    page.table.selectRow(2)  # "Navegador" en la vista; fila 0 del modelo
    page.delete()
    assert [h.name for h in cfg.hotkeys] == ["Árbol de notas", "Firma"]


def test_page_toggle_and_empty_states(qapp):
    from keypilot.ui.pages.shortcuts_page import ShortcutsPage

    cfg = Config(hotkeys=_hotkeys())
    page = ShortcutsPage(cfg)
    page.table.selectRow(0)
    page.toggle_selected()
    assert cfg.hotkeys[0].enabled is False
    assert page.stat_active.text() == "1 activo"

    page.search.setText("no existe")
    assert page.content.currentWidget() is page.empty_card
    assert page.empty_title.text() == "Sin resultados"
    page._empty_action()  # «Limpiar búsqueda»
    assert page.search.text() == ""
    assert page.content.currentWidget() is page.table

    empty = ShortcutsPage(Config())
    assert empty.empty_title.text() == "Aún no tienes atajos"
    assert not empty.edit_btn.isEnabled()


def test_others_only_lists_active_hotkeys(qapp):
    from keypilot.ui.pages.shortcuts_page import ShortcutsPage

    page = ShortcutsPage(Config(hotkeys=_hotkeys()))
    others = page._others(exclude_row=0)
    assert sorted(others.values()) == ["Árbol de notas"]  # «Firma» está inactivo
