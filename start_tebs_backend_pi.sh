#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    echo "Virtual environment not found. Run ./install_pi.sh first."
    exit 1
fi

source .venv/bin/activate
exec python -m uvicorn tebs_backend:app --host 0.0.0.0 --port 8000
