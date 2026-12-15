"""Genera packaging/icon.ico a partir del icono dibujado con Qt."""

import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication

from shortcutkeyboard.ui.icon import make_pixmap

app = QGuiApplication(sys.argv)
out = Path(__file__).with_name("icon.ico")
if not make_pixmap(256).save(str(out), "ICO"):
    sys.exit("No se pudo guardar el .ico")
print(out)
