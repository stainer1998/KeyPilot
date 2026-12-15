# Genera dist\KeyPilot.exe
# Uso: .\build.ps1
# PyInstaller escribe su log por stderr: con "Stop", PowerShell 5.1 lo trataría como error.
# Comprobamos $LASTEXITCODE en su lugar.
$ErrorActionPreference = "Continue"
$py = ".venv\Scripts\python.exe"

& $py packaging\make_icon.py
if ($LASTEXITCODE -ne 0) { throw "Fallo al generar el icono" }

& $py packaging\make_version_file.py
if ($LASTEXITCODE -ne 0) { throw "Fallo al generar la información de versión" }

# Recursos de la app (fuentes, iconos, marca) y la plantilla QSS.
# docs\branding NO se incluye: es material de diseño, no de la app.
& $py -m PyInstaller `
    --noconfirm --clean `
    --onefile --windowed `
    --name KeyPilot `
    --icon src\keypilot\resources\branding\app_icon.ico `
    --version-file build\version_info.txt `
    --paths src `
    --add-data "src\keypilot\resources;keypilot\resources" `
    --add-data "src\keypilot\ui\themes\style.qss;keypilot\ui\themes" `
    --hidden-import PySide6.QtSvg `
    --exclude-module tkinter `
    packaging\launcher.py
if ($LASTEXITCODE -ne 0) { throw "Fallo en PyInstaller" }

Write-Host "Listo: dist\KeyPilot.exe"
