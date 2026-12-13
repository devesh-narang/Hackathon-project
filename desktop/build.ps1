# Builds the obscura-india tray app as a PyInstaller one-folder app: dist\obscura-india\obscura-india.exe
# Unsigned, no installer. Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File desktop\build.ps1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Error "No .venv found. Create it first: python -m venv .venv"
}

# App dependencies plus the local shield package, then PyInstaller itself.
& $python -m pip install --disable-pip-version-check -q -r desktop\requirements.txt
& $python -m pip install --disable-pip-version-check -q -e .
& $python -m pip install --disable-pip-version-check -q pyinstaller==6.22.3
if ($LASTEXITCODE -ne 0) { Write-Error "pip install failed" }

# A tiny launcher, because PyInstaller needs a script, not "-m desktop.app".
$launcher = Join-Path $root "build\launch_obscura_india.py"
New-Item -ItemType Directory -Force (Split-Path $launcher) | Out-Null
Set-Content -Encoding utf8 $launcher @'
import sys

from desktop.app import main

sys.exit(main())
'@

# --noconsole: tray app, no terminal window. The hidden imports are loaded lazily by
# pystray, keyboard and the toast libraries, so PyInstaller cannot see them by itself.
& $python -m PyInstaller --noconfirm --clean --onedir --noconsole `
    --name obscura-india `
    --paths $root `
    --hidden-import pystray._win32 `
    --hidden-import keyboard._winkeyboard `
    --collect-submodules win11toast `
    --collect-submodules winrt `
    --collect-submodules plyer.platforms.win `
    --specpath build `
    $launcher
if ($LASTEXITCODE -ne 0) { Write-Error "PyInstaller failed" }

Write-Host "Built dist\obscura-india\obscura-india.exe"
