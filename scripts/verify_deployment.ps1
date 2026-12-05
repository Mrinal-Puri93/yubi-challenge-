<#
.SYNOPSIS
  VoiceGuard AI Local Runtime Verification Helper (Docker-free)
#>
param(
    [string]$ApiUrl = "http://127.0.0.1:8000",
    [switch]$RunLive
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

Write-Host "=== VoiceGuard AI Local Runtime Verification ===" -ForegroundColor Cyan
$verifyScript = Join-Path $RepoRoot "scripts\verify_deployment.py"
$argsList = @($verifyScript, "--api-url", $ApiUrl)
if (-not $RunLive) {
    $argsList += "--skip-live"
}

& $PythonExe @argsList
exit $LASTEXITCODE
