<#
.SYNOPSIS
  Start VoiceGuard AI natively (FastAPI backend + React JS frontend) without Docker.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $RepoRoot "frontend"
$VenvPython = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"

Write-Host "Running local database migrations (alembic upgrade head)..." -ForegroundColor Cyan
Push-Location $RepoRoot
try {
    $env:PYTHONPATH = Join-Path $RepoRoot "src"
    & $VenvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}

Write-Host "Starting VoiceGuard AI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
$env:PYTHONPATH = Join-Path $RepoRoot "src"
$backendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $RepoRoot -PassThru

Write-Host "Starting VoiceGuard AI Frontend on http://127.0.0.1:5173 ..." -ForegroundColor Green
$frontendProc = Start-Process -FilePath "cmd.exe" `
    -ArgumentList "/c", "npm run dev -- --host 127.0.0.1 --port 5173" `
    -WorkingDirectory $FrontendDir -PassThru

Write-Host "Backend PID: $($backendProc.Id) | Frontend PID: $($frontendProc.Id)" -ForegroundColor Cyan
Write-Host "Dashboard: http://127.0.0.1:5173 | API Docs: http://127.0.0.1:8000/docs"
