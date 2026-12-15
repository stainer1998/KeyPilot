# Genera dist\shortcutkeyboard.exe
# Uso: .\build.ps1
# PyInstaller escribe su log por stderr: con "Stop", PowerShell 5.1 lo trataría como error.
# Comprobamos $LASTEXITCODE en su lugar.
$ErrorActionPreference = "Continue"
$py = ".venv\Scripts\python.exe"

& $py packaging\make_icon.py
if ($LASTEXITCODE -ne 0) { throw "Fallo al generar el icono" }

& $py -m PyInstaller `
    --noconfirm --clean `
    --onefile --windowed `
    --name shortcutkeyboard `
    --icon packaging\icon.ico `
    --paths src `
    --exclude-module tkinter `
    packaging\launcher.py
if ($LASTEXITCODE -ne 0) { throw "Fallo en PyInstaller" }

Write-Host "Listo: dist\shortcutkeyboard.exe"
