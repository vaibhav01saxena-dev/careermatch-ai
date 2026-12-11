<#
.SYNOPSIS
    Safely remove reproducible caches and build artifacts while preserving user data.
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$ReproduciblePaths = @(
    ".pytest_cache",
    "frontend\dist",
    "frontend\test-results",
    "frontend\playwright-report",
    "frontend\e2e\screenshots"
)

foreach ($rel in $ReproduciblePaths) {
    $full = Join-Path $Root $rel
    if (Test-Path $full) {
        Remove-Item -Recurse -Force $full
        Write-Host "Removed: $rel"
    }
}

Get-ChildItem -Path "backend" -Recurse -Directory -Filter "__pycache__" | ForEach-Object {
    Remove-Item -Recurse -Force $_.FullName
    Write-Host "Removed: $($_.FullName)"
}

Write-Host "Cleanup complete. User resumes, SQLite database, and ONNX model were preserved."
