"""Aplica la identidad visual: fuentes, estilo Fusion, QPalette, QSS y modo de color.

Uso:
    theme = install(app, "dark")      # al arrancar
    theme.set_mode("system")          # desde Configuración
    tokens()["primary"]               # en widgets pintados a mano
    theme.changed.connect(...)        # para repintar al cambiar de tema
"""

from __future__ import annotations

import ctypes
import logging
import tempfile
from pathlib import Path
from string import Template

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory, QWidget

from keypilot.ui import resources
from keypilot.ui.themes import tokens as T

log = logging.getLogger(__name__)

MODES = ("dark", "light", "system")
_QSS_PATH = Path(__file__).with_name("style.qss")
_QSS_IMAGES = ("chevron", "chevron_up", "checkmark")

_current: ThemeManager | None = None


def tokens():
    """Paleta activa (oscura por defecto si el tema aún no se ha instalado, p. ej. en tests)."""
    return _current.palette if _current else T.DARK


def current() -> ThemeManager | None:
    return _current


def render_qss(palette, img_dir: str) -> str:
    """La plantilla style.qss con los tokens sustituidos. Falla si falta alguna variable."""
    values = T.qss_values(palette)
    values["img_dir"] = img_dir.replace("\\", "/")
    return Template(_QSS_PATH.read_text(encoding="utf-8")).substitute(values)


def register_fonts() -> list[str]:
    """Registra las fuentes de resources/fonts. Devuelve las familias cargadas."""
    families: set[str] = set()
    for ttf in sorted(resources.FONTS_DIR.glob("*.ttf")):
        font_id = QFontDatabase.addApplicationFont(str(ttf))
        if font_id < 0:
            log.warning("No se pudo cargar la fuente %s", ttf.name)
            continue
        families.update(QFontDatabase.applicationFontFamilies(font_id))
    log.info("Fuentes registradas: %s", ", ".join(sorted(families)) or "ninguna")
    return sorted(families)


def mono_font(pixel_size: int = T.FONT_SIZE_SMALL) -> QFont:
    font = QFont(T.FONT_MONO)
    font.setFamilies([T.FONT_MONO, T.FONT_MONO_FALLBACK])
    font.setPixelSize(pixel_size)
    font.setWeight(QFont.Weight.Medium)
    return font


def ui_font(pixel_size: int = T.FONT_SIZE_BODY, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont(T.FONT_UI)
    font.setFamilies([T.FONT_UI, T.FONT_UI_FALLBACK])
    font.setPixelSize(pixel_size)
    font.setWeight(weight)
    return font


def brand_font(pixel_size: int = T.FONT_SIZE_BRAND) -> QFont:
    font = QFont(T.FONT_BRAND)
    font.setFamilies([T.FONT_BRAND, T.FONT_UI_FALLBACK])
    font.setPixelSize(pixel_size)
    font.setWeight(QFont.Weight.Bold)
    return font


def _set_dark_title_bar(widget: QWidget, dark: bool) -> None:
    """Barra de título nativa oscura/clara en Windows 10 (1809+) y 11 (DWM)."""
    try:
        hwnd = int(widget.winId())
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (nuevo, antiguo)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(value), 4) == 0:
                break
    except (AttributeError, OSError):
        pass


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self, app: QApplication, mode: str = "dark"):
        super().__init__(app)
        self.app = app
        self.mode = mode if mode in MODES else "dark"
        self.palette = T.DARK
        self.fonts = register_fonts()
        app.setStyle(QStyleFactory.create("Fusion"))  # base neutra para que la QSS mande
        app.setFont(ui_font())
        app.installEventFilter(self)  # barra de título oscura en cada ventana nueva
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(self._on_system_scheme)
        self._apply()

    # --- API --------------------------------------------------------------
    def set_mode(self, mode: str) -> None:
        if mode not in MODES:
            raise ValueError(f"Tema desconocido: {mode}")
        self.mode = mode
        self._apply()

    def effective(self) -> str:
        if self.mode != "system":
            return self.mode
        hints = QGuiApplication.styleHints()
        scheme = hints.colorScheme() if hasattr(hints, "colorScheme") else None
        return "light" if scheme == Qt.ColorScheme.Light else "dark"

    @property
    def is_dark(self) -> bool:
        return self.effective() == "dark"

    # --- aplicación -------------------------------------------------------
    def _apply(self) -> None:
        name = self.effective()
        self.palette = T.THEMES[name]
        resources.clear_cache()
        self.app.setPalette(self._qpalette())
        self.app.setStyleSheet(render_qss(self.palette, str(self._materialize_images(name))))
        for w in self.app.topLevelWidgets():
            if w.isVisible():
                _set_dark_title_bar(w, self.is_dark)
        self.changed.emit()
        log.info("Tema aplicado: %s (%s)", self.mode, name)

    def _materialize_images(self, name: str) -> Path:
        """La QSS necesita imágenes con color fijo: se generan teñidas en %TEMP%."""
        out = Path(tempfile.gettempdir()) / "KeyPilot" / "qss" / name
        out.mkdir(parents=True, exist_ok=True)
        colors = {"chevron": "text_muted", "chevron_up": "text_muted", "checkmark": "text_on_primary"}
        for img in _QSS_IMAGES:
            data = resources.tinted_svg(resources.resource_path("icons", f"{img}.svg"), self.palette[colors[img]])
            target = out / f"{img}.svg"
            if not target.exists() or target.read_bytes() != data:
                target.write_bytes(data)
        return out

    def _qpalette(self) -> QPalette:
        p = self.palette
        pal = QPalette()
        roles = {
            QPalette.ColorRole.Window: p["background"],
            QPalette.ColorRole.WindowText: p["text"],
            QPalette.ColorRole.Base: p["background"],
            QPalette.ColorRole.AlternateBase: p["surface_alt"],
            QPalette.ColorRole.Text: p["text"],
            QPalette.ColorRole.Button: p["surface"],
            QPalette.ColorRole.ButtonText: p["text"],
            QPalette.ColorRole.Highlight: p["selection"],
            QPalette.ColorRole.HighlightedText: p["text"],
            QPalette.ColorRole.ToolTipBase: p["surface"],
            QPalette.ColorRole.ToolTipText: p["text"],
            QPalette.ColorRole.PlaceholderText: p["text_muted"],
            QPalette.ColorRole.Link: p["primary"],
            QPalette.ColorRole.Mid: p["border"],
            QPalette.ColorRole.Dark: p["border_strong"],
        }
        for role, color in roles.items():
            pal.setColor(role, QColor(color))
        for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText, QPalette.ColorRole.ButtonText):
            pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(p["disabled"]))
        return pal

    def _on_system_scheme(self, *_args) -> None:
        if self.mode == "system":
            self._apply()

    def eventFilter(self, obj, event):  # noqa: N802 (nombre de Qt)
        if event.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow():
            _set_dark_title_bar(obj, self.is_dark)
        return False


def install(app: QApplication, mode: str = "dark") -> ThemeManager:
    global _current
    _current = ThemeManager(app, mode)
    return _current
