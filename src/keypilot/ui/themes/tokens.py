"""Design tokens de KeyPilot: ÚNICA fuente de verdad de colores, medidas y tipografía.

Origen: docs/branding/KeyPilot_Manual_de_marca.docx (sección 03 paleta, 04 dimensiones,
02 tipografía). La QSS (style.qss), los widgets pintados a mano y los iconos SVG toman
sus valores de aquí: no escribas colores ni medidas en otros archivos.
"""

from __future__ import annotations

from types import MappingProxyType

# --- Paleta ---------------------------------------------------------------
# Tema oscuro: valores exactos del manual de marca.
DARK = MappingProxyType(
    {
        "primary": "#10B981",  # Pilot Emerald · marca y acción principal
        "primary_hover": "#34D399",
        "primary_pressed": "#047857",  # Deep Emerald
        "accent": "#6EE7B7",  # Mint Signal · acentos y selección
        "background": "#111827",  # Midnight
        "surface": "#1F2937",  # Graphite · paneles
        "surface_alt": "#18212F",  # filas alternas (entre background y surface)
        "border": "#374151",
        "border_strong": "#4B5563",
        "text": "#F9FAFB",  # Cloud White
        "text_muted": "#9CA3AF",  # Silver
        "text_on_primary": "#052E24",
        "selection": "#064E3B",
        "success": "#22C55E",
        "warning": "#F59E0B",
        "danger": "#EF4444",
        "disabled": "#6B7280",
        "info": "#38BDF8",
        "knob": "#F9FAFB",  # círculo del interruptor
    }
)

# Tema claro: DERIVADO (el manual solo fija Cloud White como fondo claro y Midnight como
# texto sobre él). Mismas familias de color; pendiente de validar por marca.
LIGHT = MappingProxyType(
    {
        "primary": "#10B981",
        "primary_hover": "#34D399",
        "primary_pressed": "#047857",
        "accent": "#047857",  # sobre fondo claro el acento debe ser oscuro (contraste)
        "background": "#F9FAFB",  # Cloud White
        "surface": "#FFFFFF",
        "surface_alt": "#F3F4F6",
        "border": "#E5E7EB",
        "border_strong": "#D1D5DB",
        "text": "#111827",  # Midnight
        "text_muted": "#4B5563",  # Silver no alcanza 4.5:1 sobre blanco
        "text_on_primary": "#052E24",
        "selection": "#D1FAE5",
        "success": "#15803D",
        "warning": "#B45309",
        "danger": "#DC2626",
        "disabled": "#9CA3AF",
        "info": "#0369A1",
        "knob": "#FFFFFF",
    }
)

THEMES = {"dark": DARK, "light": LIGHT}

# --- Medidas (píxeles lógicos; Qt los escala con el DPI) -------------------
WINDOW_SIZE = (1200, 720)
WINDOW_MIN_SIZE = (900, 540)
SIDEBAR_WIDTH = 220
CONTENT_MARGIN = 24
ROW_HEIGHT = 48
BUTTON_HEIGHT = 38  # manual: 36–40
INPUT_HEIGHT = 38
SPACE = 4  # unidad base: todos los espaciados son múltiplos de 4

RADIUS_SM = 4
RADIUS_MD = 8
RADIUS_LG = 12

ICON_SM = 16
ICON_MD = 20
ICON_LG = 24

# --- Tipografía -------------------------------------------------------------
FONT_BRAND = "Space Grotesk"  # marca (700)
FONT_UI = "Inter"  # interfaz (400/500/600)
FONT_MONO = "JetBrains Mono"  # teclas y comandos (500)
FONT_UI_FALLBACK = "Segoe UI"
FONT_MONO_FALLBACK = "Consolas"

FONT_SIZE_BODY = 14
FONT_SIZE_SMALL = 12
FONT_SIZE_TITLE = 24
FONT_SIZE_BRAND = 20
FONT_SIZE_SECTION = 16
FONT_SIZE_HERO = 32  # nombre de marca en "Acerca de"


def qss_values(palette: MappingProxyType) -> dict[str, str]:
    """Variables disponibles en style.qss como $nombre."""
    values = dict(palette)
    values.update(
        font_ui=f'"{FONT_UI}", "{FONT_UI_FALLBACK}"',
        font_mono=f'"{FONT_MONO}", "{FONT_MONO_FALLBACK}"',
        font_brand=f'"{FONT_BRAND}", "{FONT_UI_FALLBACK}"',
        fs_body=f"{FONT_SIZE_BODY}px",
        fs_small=f"{FONT_SIZE_SMALL}px",
        fs_title=f"{FONT_SIZE_TITLE}px",
        fs_brand=f"{FONT_SIZE_BRAND}px",
        fs_section=f"{FONT_SIZE_SECTION}px",
        fs_hero=f"{FONT_SIZE_HERO}px",
        r_sm=f"{RADIUS_SM}px",
        r_md=f"{RADIUS_MD}px",
        r_lg=f"{RADIUS_LG}px",
        btn_h=f"{BUTTON_HEIGHT}px",
        input_h=f"{INPUT_HEIGHT}px",
        sidebar_w=f"{SIDEBAR_WIDTH}px",
    )
    return values
