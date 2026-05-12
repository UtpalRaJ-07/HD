#!/usr/bin/env bash
# Test different bandwidth modes to find the most stable configuration

set -euo pipefail

echo "=== TEBS HUMDETECTOR Bandwidth Mode Tester ==="
echo ""
echo "This script will help you test different bandwidth modes to reduce X_LINK_ERROR"
echo ""

SERVICE_FILE="/etc/systemd/system/tebs-humdetector.service"

# Function to update service with environment variables
update_service() {
    local disable_depth=$1
    local use_grayscale=$2
    local mode_name=$3
    
    echo "Testing: $mode_name"
    echo "  - Depth Pipeline: $([ "$disable_depth" == "1" ] && echo "DISABLED" || echo "ENABLED")"
    echo "  - RGB Mode: $([ "$use_grayscale" == "1" ] && echo "GRAYSCALE" || echo "COLOR")"
    echo ""
    
    # Create temporary service file
    sudo tee "$SERVICE_FILE" > /dev/null <<EOF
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
Environment=TEBS_DISABLE_DEPTH=$disable_depth
Environment=TEBS_USE_GRAYSCALE=$use_grayscale
ExecStart=/home/tebs/human-detector/.venv/bin/python -m uvicorn tebs_backend:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
    
    # Reload and restart service
    sudo systemctl daemon-reload
    sudo systemctl restart tebs-humdetector.service
    
    echo "Service restarted. Waiting 10 seconds for startup..."
    sleep 10
    
    echo "Check the web UI at http://localhost:8000"
    echo "Monitor the logs for X_LINK_ERROR:"
    echo "  sudo journalctl -u tebs-humdetector.service -f"
    echo ""
    read -p "Press Enter when ready to try next mode (or Ctrl+C to stop)..."
    echo ""
}

echo "We'll test 4 different modes:"
echo "1. Full Mode (RGB + Depth) - Current default"
echo "2. RGB Only (No Depth) - Saves ~50% bandwidth"
echo "3. Grayscale + Depth - Saves ~66% RGB bandwidth"
echo "4. Grayscale Only (No Depth) - Minimum bandwidth"
echo ""
read -p "Press Enter to start testing..."
echo ""

# Mode 1: Full mode (current default)
update_service "0" "0" "Mode 1: Full (RGB + Depth)"

# Mode 2: RGB only (no depth)
update_service "1" "0" "Mode 2: RGB Only (No Depth) - RECOMMENDED"

# Mode 3: Grayscale + Depth
update_service "0" "1" "Mode 3: Grayscale + Depth"

# Mode 4: Grayscale only (minimum bandwidth)
update_service "1" "1" "Mode 4: Grayscale Only (Minimum Bandwidth)"

echo "=== Testing Complete ==="
echo ""
echo "Which mode worked best for you?"
echo "To permanently set a mode, edit the service file:"
echo "  sudo nano /etc/systemd/system/tebs-humdetector.service"
echo ""
echo "Add these environment variables:"
echo "  Environment=TEBS_DISABLE_DEPTH=1    # To disable depth"
echo "  Environment=TEBS_USE_GRAYSCALE=1    # To use grayscale"
echo ""
echo "Then reload and restart:"
echo "  sudo systemctl daemon-reload"
echo "  sudo systemctl restart tebs-humdetector.service"
