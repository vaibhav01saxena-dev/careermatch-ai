<#
.SYNOPSIS
    Lightweight Windows setup script for CareerMatch AI (ONNX CPU, no PyTorch).
#>
param(
    [switch]$WithDev,
    [switch]$WithFrontend
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating Python 3.13 virtual environment..."
    py -3.13 -m venv .venv
}

& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
# Install SQLAlchemy in pure-Python mode so optional Cython .pyd extensions
# do not trigger Windows Application Control / WDAC blocks.
$env:DISABLE_SQLALCHEMY_CEXT = "1"
if ($WithDev) {
    & ".\.venv\Scripts\python.exe" -m pip install --no-binary sqlalchemy -r requirements-dev.txt
} else {
    & ".\.venv\Scripts\python.exe" -m pip install --no-binary sqlalchemy -r requirements.txt
}

Write-Host "Downloading minimal ONNX CPU model files..."
& ".\.venv\Scripts\python.exe" "scripts\download_model.py"

Write-Host "Applying Alembic database migrations..."
& ".\.venv\Scripts\python.exe" -m alembic upgrade head

if ($WithFrontend) {
    Push-Location (Join-Path $Root "frontend")
    try {
        npm.cmd ci
    } finally {
        Pop-Location
    }
}

Write-Host "Setup complete."
