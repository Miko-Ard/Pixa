$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root "backend\.venv\Scripts\python.exe"

Write-Host "Starting FastAPI backend on http://127.0.0.1:18765 ..." -ForegroundColor Cyan
Start-Process -FilePath $Python -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--host", "127.0.0.1", "--port", "18765" -WorkingDirectory "$Root\backend"

Write-Host "Starting Vite dev server on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
Push-Location "$Root\frontend"
npm run dev
Pop-Location
