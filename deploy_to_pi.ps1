param(
    [Parameter(Mandatory = $true)]
    [string]$PiUser,

    [Parameter(Mandatory = $true)]
    [string]$PiHost,

    [int]$SshPort = 22,
    [string]$RemoteDir = "",
    [switch]$InstallService
)

$ErrorActionPreference = "Stop"

if (-not $RemoteDir) {
    $RemoteDir = "/home/$PiUser/human-detector"
}

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$archiveName = "human-detector-deploy.tar.gz"
$tempArchive = Join-Path $env:TEMP $archiveName

$sshCmd = Get-Command ssh -ErrorAction SilentlyContinue
$scpCmd = Get-Command scp -ErrorAction SilentlyContinue
if (-not $sshCmd -or -not $scpCmd) {
    throw "OpenSSH client tools are required (ssh/scp). Install them from Optional Features in Windows."
}

Write-Host "[DEPLOY] Packaging project files..."
if (Test-Path $tempArchive) {
    Remove-Item $tempArchive -Force
}

Push-Location $projectRoot
try {
    $tarArgs = @(
        "-czf", $tempArchive,
        "--exclude=.git",
        "--exclude=.venv",
        "--exclude=.venv311",
        "--exclude=.cache",
        "--exclude=__pycache__",
        "--exclude=HUMDETECTOR",
        "--exclude=tebs_ui/node_modules",
        "--exclude=diagnostic_output.txt",
        "--exclude=dmesg_output.txt",
        "--exclude=service_logs.txt",
        "."
    )
    & tar @tarArgs
}
finally {
    Pop-Location
}

Write-Host "[DEPLOY] Uploading archive to $PiUser@$PiHost..."
& scp -P $SshPort $tempArchive "$PiUser@$PiHost`:~/$archiveName"
if ($LASTEXITCODE -ne 0) {
    throw "SCP upload failed with exit code $LASTEXITCODE"
}

Write-Host "[DEPLOY] Extracting and installing on Raspberry Pi..."
$installServiceFlag = if ($InstallService) { "1" } else { "0" }

$remoteCommand = "mkdir -p '$RemoteDir'; tar -xzf ~/$archiveName -C '$RemoteDir'; cd '$RemoteDir'; sed -i 's/\r$//' install_pi.sh start_tebs_backend_pi.sh scripts/pi_remote_setup.sh; chmod +x install_pi.sh start_tebs_backend_pi.sh scripts/pi_remote_setup.sh; bash ./scripts/pi_remote_setup.sh '$RemoteDir' '$installServiceFlag' '$PiUser'"

& ssh -p $SshPort "$PiUser@$PiHost" $remoteCommand
if ($LASTEXITCODE -ne 0) {
    throw "Remote setup failed with exit code $LASTEXITCODE"
}

Write-Host ""
Write-Host "[DEPLOY] Done."
Write-Host "[DEPLOY] Backend URL: http://$PiHost`:8000"
Write-Host "[DEPLOY] Health check: http://$PiHost`:8000/api/status"
Write-Host ""
Write-Host "[DEPLOY] Next steps:"
Write-Host "  1. SSH to Pi: ssh $PiUser@$PiHost"
Write-Host "  2. Run diagnostic: cd $RemoteDir ; source .venv/bin/activate ; python diagnose_pi.py"
Write-Host "  3. Manual start: cd $RemoteDir ; ./start_tebs_backend_pi.sh"
if ($InstallService) {
    Write-Host "  4. Check service: sudo systemctl status tebs-humdetector.service"
    Write-Host "  5. View logs: journalctl -u tebs-humdetector.service -n 100 --no-pager"
}
Write-Host ""
Write-Host "[DEPLOY] Troubleshooting guide: $RemoteDir/RASPBERRY_PI_TROUBLESHOOTING.md"
