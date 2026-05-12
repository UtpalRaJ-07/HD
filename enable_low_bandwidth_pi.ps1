# Enable low-bandwidth mode on Raspberry Pi from Windows

$piHost = "tebs@172.18.231.239"

Write-Host "=== Enabling Low-Bandwidth Mode on Pi ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "Copying files to Pi..." -ForegroundColor Yellow
scp platform_config.py tebs_backend.py enable_low_bandwidth_mode.sh $piHost":/home/tebs/human-detector/"

Write-Host ""
Write-Host "Making script executable..." -ForegroundColor Yellow
ssh $piHost "chmod +x /home/tebs/human-detector/enable_low_bandwidth_mode.sh"

Write-Host ""
Write-Host "Enabling low-bandwidth mode..." -ForegroundColor Yellow
ssh $piHost "cd /home/tebs/human-detector && echo 'y' | sudo bash enable_low_bandwidth_mode.sh"

Write-Host ""
Write-Host "Waiting for service to start..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

Write-Host ""
Write-Host "Checking status..." -ForegroundColor Yellow
ssh $piHost "curl -s http://localhost:8000/api/status | python3 -m json.tool | grep -E '(running|state|message)' | head -5"

Write-Host ""
Write-Host "=== Low-Bandwidth Mode Enabled ===" -ForegroundColor Green
Write-Host ""
Write-Host "What changed:" -ForegroundColor Cyan
Write-Host "  - Depth pipeline: DISABLED (saves ~50% USB bandwidth)"
Write-Host "  - RGB feed: Still working"
Write-Host "  - Person detection: Still working"
Write-Host ""
Write-Host "This should significantly reduce X_LINK_ERROR!" -ForegroundColor Green
Write-Host ""
Write-Host "Open http://172.18.231.239:8000 to see the result" -ForegroundColor Yellow
