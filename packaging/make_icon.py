"""Genera src/keypilot/resources/branding/app_icon.ico desde los SVG de marca.

ICO con varias medidas (16–256 px), cada una como PNG embebido (formato válido desde
Windows Vista). Se escribe a mano porque el plugin ICO de Qt solo guarda una medida.
"""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication

from keypilot.ui import resources

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def png_bytes(size: int) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not resources.app_icon_pixmap(size).save(buffer, "PNG"):
        raise RuntimeError(f"No se pudo renderizar el icono de {size} px")
    return bytes(buffer.data())


def build_ico(images: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, data in images:
        dim = 0 if size >= 256 else size  # 0 significa 256 en el formato ICO
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    return header + entries + blobs


def main() -> None:
    app = QGuiApplication(sys.argv)  # noqa: F841 (QtSvg necesita la aplicación)
    out = resources.BRANDING_DIR / "app_icon.ico"
    out.write_bytes(build_ico([(s, png_bytes(s)) for s in SIZES]))
    print(out)


if __name__ == "__main__":
    main()
