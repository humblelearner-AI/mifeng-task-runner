$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python 3.11+ was not found in PATH."
}

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

$python = Join-Path (Get-Location) ".venv\Scripts\python.exe"
& $python -m pip install --upgrade pip
& $python -m pip install -e .
Write-Host ""
Write-Host "Installed. Next:"
Write-Host "  .venv\Scripts\mifeng-runner doctor --json"
Write-Host "  .venv\Scripts\mifeng-runner init"
