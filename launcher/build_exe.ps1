$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root "backend\.venv\Scripts\python.exe"
$Frontend = Join-Path $Root "frontend"

Write-Host "[1/3] Building React frontend..." -ForegroundColor Cyan
Push-Location $Frontend
npm run build
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Frontend build failed ($LASTEXITCODE)" }
Pop-Location

Write-Host "[2/3] Ensuring PyInstaller is installed..." -ForegroundColor Cyan
uv pip install --python $Python pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Failed to install PyInstaller ($LASTEXITCODE)" }

Write-Host "[3/3] Building dist\Pixa\Pixa.exe..." -ForegroundColor Cyan
& $Python -m PyInstaller `
  --noconfirm `
  --onedir `
  --windowed `
  --name "Pixa" `
  --icon "$Root\src-tauri\icons\icon.ico" `
  --paths "$Root\backend" `
  --add-data "$Root\frontend\dist;frontend\dist" `
  --collect-data "faster_whisper" `
  --collect-binaries "ctranslate2" `
  --collect-all "sounddevice" `
  --hidden-import "uvicorn.logging" `
  --hidden-import "uvicorn.loops.auto" `
  --hidden-import "uvicorn.protocols.http.auto" `
  --hidden-import "uvicorn.protocols.websockets.auto" `
  --hidden-import "uvicorn.lifespan.on" `
  --hidden-import "webview.platforms.edgechromium" `
  --hidden-import "clr_loader" `
  --hidden-import "pythonnet" `
  --hidden-import "pystray._win32" `
  --hidden-import "pynput.keyboard._win32" `
  --hidden-import "pynput.mouse._win32" `
  "$Root\launcher\pixa_desktop.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed ($LASTEXITCODE)" }

Write-Host "Build complete: $Root\dist\Pixa\Pixa.exe" -ForegroundColor Green
