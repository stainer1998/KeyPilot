"""Genera build/version_info.txt para PyInstaller (--version-file) desde keypilot.__version__.

Así el .exe muestra en Propiedades → Detalles el nombre del producto, la descripción y la versión.
"""

from pathlib import Path

from keypilot import APP_NAME, __version__

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "version_info.txt"


def main() -> None:
    parts = [int(p) for p in __version__.split(".")[:4]]
    parts += [0] * (4 - len(parts))
    nums = tuple(parts)
    text = f"""# Generado por packaging/make_version_file.py: no editar a mano.
VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([
      StringTable('0C0A04B0', [
        StringStruct('ProductName', '{APP_NAME}'),
        StringStruct('FileDescription', '{APP_NAME}: gestor de atajos de teclado globales'),
        StringStruct('FileVersion', '{__version__}'),
        StringStruct('ProductVersion', '{__version__}'),
        StringStruct('InternalName', '{APP_NAME}'),
        StringStruct('OriginalFilename', '{APP_NAME}.exe'),
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [0x0C0A, 1200])])
  ]
)
"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
