#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${1:-$PWD}"
INSTALL_SERVICE="${2:-0}"
SERVICE_USER="${3:-$USER}"

cd "$PROJECT_DIR"

echo "[PI] Setting script permissions..."
chmod +x install_pi.sh start_tebs_backend_pi.sh diagnose_pi.py scripts/pi_remote_setup.sh

echo "[PI] Installing system packages..."
sudo apt-get update

BASE_PACKAGES=(
    python3-venv
    python3-pip
    python3-dev
    build-essential
    pkg-config
    libopenblas-dev
    libjpeg-dev
    libtiff-dev
    libavcodec-dev
    libavformat-dev
    libswscale-dev
    libgstreamer1.0-dev
    gstreamer1.0-tools
    gstreamer1.0-plugins-base
    gstreamer1.0-plugins-good
    gstreamer1.0-libav
    espeak
    espeak-ng
    alsa-utils
    ffmpeg
    curl
)

OPTIONAL_PACKAGES=(
    libatlas-base-dev
    libatlas-dev
    libxvidcore-dev
    libx264-dev
    libgtk2.0-dev
    libgtk-3-dev
    libcanberra-gtk-module
    libcanberra-gtk3-module
)

sudo apt-get install -y "${BASE_PACKAGES[@]}"

for pkg in "${OPTIONAL_PACKAGES[@]}"; do
    if apt-cache show "$pkg" >/dev/null 2>&1; then
        sudo apt-get install -y "$pkg" || true
    fi
done

if [ ! -d ".venv" ]; then
    echo "[PI] Creating virtual environment..."
    python3 -m venv .venv
fi

source .venv/bin/activate

echo "[PI] Upgrading pip tooling..."
python -m pip install --upgrade pip setuptools wheel

echo "[PI] Installing Python dependencies..."
pip install -r requirements.txt

echo "[PI] Verifying DepthAI import..."
python -c "import depthai as dai; print('DepthAI OK:', dai.__version__)"

if [ "$INSTALL_SERVICE" = "1" ]; then
    echo "[PI] Installing systemd service..."
    SERVICE_PATH="/etc/systemd/system/tebs-humdetector.service"
    sudo tee "$SERVICE_PATH" > /dev/null <<EOF
[Unit]
Description=TEBS HUMDETECTOR Backend
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$SERVICE_USER
WorkingDirectory=$PROJECT_DIR
Environment=PYTHONUNBUFFERED=1
ExecStart=$PROJECT_DIR/.venv/bin/python -m uvicorn tebs_backend:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
    sudo systemctl daemon-reload
    sudo systemctl enable tebs-humdetector.service
    sudo systemctl restart tebs-humdetector.service
    sudo systemctl status --no-pager tebs-humdetector.service || true
fi

echo ""
echo "[PI] Setup complete."
echo "[PI] Platform detection:"
source .venv/bin/activate && python -c "from platform_config import print_platform_info; print_platform_info()"
echo ""
echo "[PI] Test device list:"
source .venv/bin/activate && python -c "import depthai as dai; devs=dai.Device.getAllAvailableDevices(); print(f'Found {len(devs)} device(s)'); [print(d) for d in devs]"
echo ""
echo "[PI] Run full diagnostic: ./diagnose_pi.py"
echo "[PI] Start backend manually: ./start_tebs_backend_pi.sh"
echo "[PI] Troubleshooting guide: cat RASPBERRY_PI_TROUBLESHOOTING.md"
