#!/usr/bin/env bash
# Enable low-bandwidth mode (RGB only, no depth) to reduce X_LINK_ERROR

set -euo pipefail

echo "=== Enabling Low-Bandwidth Mode ==="
echo ""
echo "This will:"
echo "  ✓ Disable depth pipeline (saves ~50% USB bandwidth)"
echo "  ✓ Keep RGB + person detection working"
echo "  ✓ Should significantly reduce X_LINK_ERROR"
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
Environment=TEBS_DISABLE_DEPTH=1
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
echo "✓ Low-bandwidth mode enabled!"
echo ""
echo "What changed:"
echo "  - Depth pipeline: DISABLED"
echo "  - RGB feed: Still working"
echo "  - Person detection: Still working"
echo "  - USB bandwidth: Reduced by ~50%"
echo ""
echo "Check status:"
echo "  sudo systemctl status tebs-humdetector.service"
echo ""
echo "Monitor logs:"
echo "  sudo journalctl -u tebs-humdetector.service -f"
echo ""
echo "Web UI: http://localhost:8000"
echo ""
echo "To disable low-bandwidth mode, run:"
echo "  ./disable_low_bandwidth_mode.sh"
