#!/usr/bin/env bash
set -euo pipefail

# System packages needed for audio + Python builds on Raspberry Pi OS
sudo apt update
sudo apt upgrade -y

sudo apt install -y \
    python3-venv \
    python3-pip \
    espeak \
    espeak-ng \
    alsa-utils \
    libatlas-base-dev

if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi

source .venv/bin/activate
python -m pip install --upgrade pip wheel setuptools
pip install -r requirements.txt

echo ""
echo "Setup complete."
echo "Activate env with: source .venv/bin/activate"
echo "Run detector with: python detect.py --alert-distance 3"
