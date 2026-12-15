"""Resolución y carga de recursos (SVG, fuentes, iconos) en desarrollo y en el .exe.

Todos los recursos viven en src/keypilot/resources/. `Path(__file__)` apunta a la misma
estructura dentro del bundle de PyInstaller (build.ps1 copia la carpeta con --add-data),
así que no hay rutas absolutas ni dependencias del equipo de desarrollo.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

RESOURCES_DIR = Path(__file__).resolve().parent.parent / "resources"
ICONS_DIR = RESOURCES_DIR / "icons"
BRANDING_DIR = RESOURCES_DIR / "branding"
FONTS_DIR = RESOURCES_DIR / "fonts"


def resource_path(*parts: str) -> Path:
    path = RESOURCES_DIR.joinpath(*parts)
    if not path.exists():
        raise FileNotFoundError(f"Recurso no encontrado: {path}")
    return path


@lru_cache(maxsize=None)
def svg_source(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def tinted_svg(path: Path, color: str) -> bytes:
    """El SVG con `currentColor` sustituido por `color`."""
    return svg_source(path).replace("currentColor", color).encode("utf-8")


def render_svg(path: Path, size: int, color: str, dpr: float = 1.0) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(tinted_svg(path, color)))
    px = max(1, round(size * dpr))
    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, px, px))
    painter.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


@lru_cache(maxsize=512)
def _icon(path: Path, color: str, size: int) -> QIcon:
    icon = QIcon()
    for dpr in (1.0, 1.25, 1.5, 2.0):  # nítido con cualquier escala de Windows
        icon.addPixmap(render_svg(path, size, color, dpr))
    return icon


def icon(name: str, color: str | None = None, size: int = 20) -> QIcon:
    """Icono de interfaz (resources/icons/<name>.svg) teñido con un color de los tokens."""
    if color is None:
        from keypilot.ui.themes.theme_manager import tokens

        color = tokens()["text"]
    return _icon(resource_path("icons", f"{name}.svg"), color, size)


def branding_pixmap(name: str, size: int, color: str = "#10B981", dpr: float = 1.0) -> QPixmap:
    return render_svg(resource_path("branding", f"{name}.svg"), size, color, dpr)


APP_ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def app_icon_pixmap(size: int, paused: bool = False) -> QPixmap:
    """Una medida del icono de la app. ≤32 px usa la versión simplificada (manual: legibilidad).
    También lo usa packaging/make_icon.py para generar el .ico del ejecutable."""
    from keypilot.ui.themes.tokens import DARK

    tile = DARK["disabled"] if paused else DARK["primary"]
    name = "app_icon_small" if size <= 32 else "app_icon"
    return render_svg(resource_path("branding", f"{name}.svg"), size, tile)


@lru_cache(maxsize=4)
def app_icon(paused: bool = False) -> QIcon:
    """Icono de la app / bandeja (todas las medidas)."""
    icon = QIcon()
    for size in APP_ICON_SIZES:
        icon.addPixmap(app_icon_pixmap(size, paused))
    return icon


def clear_cache() -> None:
    """Tras cambiar de tema: los iconos se vuelven a teñir con la nueva paleta."""
    _icon.cache_clear()


def icon_size(size: int) -> QSize:
    return QSize(size, size)
