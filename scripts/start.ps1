<#
.SYNOPSIS
    Start the CareerMatch AI FastAPI backend and React Vite frontend locally.
.PARAMETER BackendPort
    Port for the FastAPI backend (default: 8000).
.PARAMETER FrontendPort
    Port for the Vite frontend dev server (default: 5173).
#>
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$PythonExe = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    throw "Virtual environment not found. Run .\scripts\setup.ps1 -WithFrontend first."
}

$FrontendDir = Join-Path $Root "frontend"
$EnvExample = Join-Path $FrontendDir ".env.example"
$EnvFile = Join-Path $FrontendDir ".env"
if (-not (Test-Path $EnvFile) -and (Test-Path $EnvExample)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "Created frontend\.env from frontend\.env.example"
}

Write-Host "Applying database migrations..."
& $PythonExe -m alembic upgrade head

$env:CAREERMATCH_CORS_ORIGINS = "http://localhost:$FrontendPort,http://127.0.0.1:$FrontendPort"
Write-Host "Starting FastAPI backend on http://127.0.0.1:$BackendPort ..."
$BackendProc = Start-Process -FilePath $PythonExe `
    -ArgumentList "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "$BackendPort" `
    -WorkingDirectory $Root `
    -PassThru

try {
    Write-Host "Starting Vite frontend on http://localhost:$FrontendPort ..."
    Push-Location $FrontendDir
    $env:VITE_API_BASE_URL = "http://127.0.0.1:$BackendPort"
    & npm.cmd run dev -- --port $FrontendPort
} finally {
    Pop-Location -ErrorAction SilentlyContinue
    if ($BackendProc -and -not $BackendProc.HasExited) {
        Write-Host "Stopping FastAPI backend..."
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
