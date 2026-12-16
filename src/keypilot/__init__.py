"""KeyPilot: gestor de atajos de teclado globales para Windows."""

__version__ = "1.0.0"  # fuente única: pyproject.toml, el .exe y "Acerca de" leen este valor

APP_NAME = "KeyPilot"  # nombre visible, carpeta en %APPDATA% y entrada de inicio con Windows
MODULE_NAME = "keypilot"  # paquete de Python (python -m keypilot)

# Nombre que tenía la app antes de llamarse KeyPilot (para migrar su configuración).
LEGACY_APP_NAME = "shortcutkeyboard"
