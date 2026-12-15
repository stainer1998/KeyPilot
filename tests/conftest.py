"""Configuración común: Qt sin ventanas (offscreen) y una sola QApplication."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from keypilot.ui.themes import theme_manager

    if theme_manager.current() is None:
        theme_manager.install(app, "dark")
    return app
