# Quick Pi Status Check Script
# Run this to verify everything is working

Write-Host "=== TEBS HUMDETECTOR Pi Status Check ===" -ForegroundColor Cyan
Write-Host ""

$piHost = "tebs@172.18.231.239"

Write-Host "1. Checking service status..." -ForegroundColor Yellow
ssh $piHost "sudo systemctl is-active tebs-humdetector.service"

Write-Host ""
Write-Host "2. Checking Python version..." -ForegroundColor Yellow
ssh $piHost "cd /home/tebs/human-detector && source .venv/bin/activate && python --version"

Write-Host ""
Write-Host "3. Checking environment variable..." -ForegroundColor Yellow
$processId = ssh $piHost "pgrep -f 'uvicorn tebs_backend'"
if ($processId) {
    ssh $piHost "strings /proc/$processId/environ | grep TEBS_ALLOW_UNSUPPORTED_DEPTHAI"
}

Write-Host ""
Write-Host "4. Checking backend API..." -ForegroundColor Yellow
ssh $piHost "curl -s http://localhost:8000/api/status | python3 -m json.tool | grep -E '(running|starting|startup_error|compatibility_error|state|message)' | head -8"

Write-Host ""
Write-Host "5. Checking error logs..." -ForegroundColor Yellow
ssh $piHost "curl -s http://localhost:8000/api/errors/summary | python3 -m json.tool | grep -E '(error_count|session_id)'"

Write-Host ""
Write-Host "6. Checking USB devices..." -ForegroundColor Yellow
ssh $piHost "lsusb | grep -i 'luxonis\|oak\|movidius' || echo 'No OAK-D camera detected'"

Write-Host ""
Write-Host "=== Status Check Complete ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "To view error logs in browser, open: http://172.18.231.239:8000" -ForegroundColor Green
Write-Host "Then click the 'Error Logs' button in Control Desk" -ForegroundColor Green
