param(
    [string]$VenvPath = '.venv311',
    [switch]$Recreate
)

$ErrorActionPreference = 'Stop'

Write-Host 'TEBS OAK-D Windows setup (Python 3.11)' -ForegroundColor Cyan
Write-Host "Project: $PWD"

function Find-Python311 {
    $candidates = @()

    if (Get-Command py -ErrorAction SilentlyContinue) {
        $candidates += , @('py', '-3.11')
    }

    if (Get-Command python3.11 -ErrorAction SilentlyContinue) {
        $candidates += , @('python3.11')
    }

    if (Get-Command python -ErrorAction SilentlyContinue) {
        $candidates += , @('python')
    }

    foreach ($cmd in $candidates) {
        try {
            $ver = & $cmd[0] @($cmd[1..($cmd.Length - 1)]) -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            if ($ver -eq '3.11') {
                return $cmd
            }
        }
        catch {
            continue
        }
    }

    return $null
}

$pythonCmd = Find-Python311
if (-not $pythonCmd) {
    Write-Host ''
    Write-Host 'Python 3.11 not found.' -ForegroundColor Red
    Write-Host 'Install Python 3.11 first, then rerun this script.' -ForegroundColor Yellow
    Write-Host 'Download: https://www.python.org/downloads/release/python-3119/'
    exit 1
}

Write-Host "Using Python command: $($pythonCmd -join ' ')"

if ((Test-Path $VenvPath) -and $Recreate) {
    Write-Host "Removing existing environment: $VenvPath"
    Remove-Item -Recurse -Force $VenvPath
}

if (-not (Test-Path $VenvPath)) {
    Write-Host "Creating virtual environment ($VenvPath)..."
    & $pythonCmd[0] @($pythonCmd[1..($pythonCmd.Length - 1)]) -m venv $VenvPath
}
else {
    Write-Host "Virtual environment already exists: $VenvPath"
}

$pythonExe = Join-Path $PWD "$VenvPath\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    Write-Host "Virtual environment python not found at: $pythonExe" -ForegroundColor Red
    exit 1
}

Write-Host 'Upgrading pip/setuptools/wheel...'
& $pythonExe -m pip install --upgrade pip setuptools wheel

Write-Host 'Installing project dependencies...'
& $pythonExe -m pip install -r requirements.txt

if ($LASTEXITCODE -ne 0) {
    Write-Host ''
    Write-Host 'Primary dependency install failed. Retrying without playsound (optional)...' -ForegroundColor Yellow
    $tmpReq = Join-Path $PWD '.requirements_py311.tmp.txt'
    try {
        Get-Content '.\requirements.txt' | Where-Object { $_ -notmatch '^\s*playsound\s*==' } | Set-Content $tmpReq
        & $pythonExe -m pip install -r $tmpReq
        if ($LASTEXITCODE -ne 0) {
            throw 'Dependency installation failed even after optional playsound fallback.'
        }
        Write-Host 'Installed dependencies without playsound. This is acceptable for current runtime.' -ForegroundColor Yellow
    }
    finally {
        if (Test-Path $tmpReq) {
            Remove-Item -Force $tmpReq
        }
    }
}

Write-Host ''
Write-Host 'Setup complete.' -ForegroundColor Green
Write-Host "Activate env: .\$VenvPath\Scripts\Activate.ps1"
Write-Host "Run backend: .\$VenvPath\Scripts\python.exe -m uvicorn tebs_backend:app --host 127.0.0.1 --port 8000"
Write-Host "Run detector: .\$VenvPath\Scripts\python.exe detect.py --alert-distance 3"
Write-Host ''
Write-Host 'If policy blocks scripts in this terminal:'
Write-Host 'Set-ExecutionPolicy -Scope Process Bypass'
