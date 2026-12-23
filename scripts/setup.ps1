# Recreate the KinetiDeck workspace virtual environment from scratch.
# Usage (from anywhere):  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
Write-Host "KinetiDeck setup in $root"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating virtual environment..."
    python -m venv .venv
}
& .\.venv\Scripts\python.exe -m pip install --quiet --upgrade pip
& .\.venv\Scripts\python.exe -m pip install --quiet -r requirements.txt
& .\.venv\Scripts\python.exe -m pip install --quiet -e .
Write-Host "Running doctor..."
& .\.venv\Scripts\kd.exe doctor
Write-Host ""
Write-Host "Done. Try:  .\kd.cmd demo"
