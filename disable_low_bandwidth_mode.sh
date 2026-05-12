#!/usr/bin/env bash
# Disable low-bandwidth mode (restore full RGB + Depth)

set -euo pipefail

echo "=== Disabling Low-Bandwidth Mode ==="
echo ""
echo "This will restore full mode:"
echo "  ✓ Enable depth pipeline"
echo "  ✓ RGB in color mode"
echo ""
read -p "Continue? (y/n) " -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Cancelled."
    exit 0
fi

SERVICE_FILE="/etc/systemd/system/tebs-humdetector.service"

echo "Updating service configuration..."

sudo tee "$SERVICE_FILE" > /dev/null <<'EOF'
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
EOF

echo "Reloading systemd..."
sudo systemctl daemon-reload

echo "Restarting service..."
sudo systemctl restart tebs-humdetector.service

echo ""
echo "✓ Full mode restored!"
echo ""
echo "Check status:"
echo "  sudo systemctl status tebs-humdetector.service"
echo ""
echo "Web UI: http://localhost:8000"
