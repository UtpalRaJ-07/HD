# Restore full depth mode on Raspberry Pi

$piHost = "tebs@172.18.231.239"

Write-Host "=== Restoring Full Depth Mode ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "This will enable proper OAK-D depth processing for accurate distance detection" -ForegroundColor Yellow
Write-Host ""

Write-Host "Updating service configuration..." -ForegroundColor Yellow

# Create service file with full depth enabled
$serviceContent = @'
[Unit]
Description=TEBS HUMDETECTOR Backend
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=tebs
WorkingDirectory=/home/tebs/human-detector
Environment=PYTHONUNBUFFERED=1
Environment=TEBS_ALLOW_UNSUPPORTED_DEPTHAI=1
ExecStart=/home/tebs/human-detector/.venv/bin/python -m uvicorn tebs_backend:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
'@

# Write to temp file
$serviceContent | Out-File -FilePath "temp_service.txt" -Encoding ASCII

# Copy to Pi and install
scp temp_service.txt "${piHost}:/tmp/tebs-humdetector.service"
ssh $piHost "sudo mv /tmp/tebs-humdetector.service /etc/systemd/system/tebs-humdetector.service"
ssh $piHost "sudo systemctl daemon-reload"
ssh $piHost "sudo systemctl restart tebs-humdetector.service"

Remove-Item "temp_service.txt"

Write-Host ""
Write-Host "Waiting for service to start..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

Write-Host ""
Write-Host "Full depth mode restored!" -ForegroundColor Green
Write-Host ""
Write-Host "What is enabled now:" -ForegroundColor Cyan
Write-Host "  - RGB feed (color)"
Write-Host "  - Depth pipeline (OAK-D depth processing)"
Write-Host "  - Accurate distance measurements"
Write-Host "  - Person detection"
Write-Host ""
Write-Host "Note: X_LINK_ERROR may occur due to USB bandwidth" -ForegroundColor Yellow
Write-Host "Recommendation: Use a powered USB hub for stable operation" -ForegroundColor Yellow
Write-Host ""
Write-Host "Open http://172.18.231.239:8000 to see full depth processing" -ForegroundColor Green
