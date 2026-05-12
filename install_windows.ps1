$ErrorActionPreference = 'Stop'

Write-Host 'Creating virtual environment (.venv)...'
if (-not (Test-Path '.venv')) {
    py -3 -m venv .venv
}

$pythonExe = Join-Path $PWD '.venv\Scripts\python.exe'

Write-Host 'Upgrading pip/setuptools/wheel...'
& $pythonExe -m pip install --upgrade pip setuptools wheel

Write-Host 'Installing project dependencies...'
& $pythonExe -m pip install -r requirements.txt

Write-Host ''
Write-Host 'Setup complete.'
Write-Host 'Activate env: .\.venv\Scripts\Activate.ps1'
Write-Host 'Run detector: python detect.py --alert-distance 3'
