#!/usr/bin/env bash
# Fix service to use port 8000 instead of 8001

cat << 'EOF' | sudo tee /etc/systemd/system/tebs-humdetector.service
[Unit]
Description=TEBS HUMDETECTOR Backend
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=tebs
WorkingDirectory=/home/tebs/human-detector
Environment=PYTHONUNBUFFERED=1
ExecStart=/home/tebs/human-detector/.venv/bin/python -m uvicorn tebs_backend:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl restart tebs-humdetector.service
sudo systemctl status tebs-humdetector.service --no-pager

echo ""
echo "Service now running on port 8000"
echo "Open: http://172.18.231.239:8000"
