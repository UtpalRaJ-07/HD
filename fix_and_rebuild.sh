#!/usr/bin/env bash
set -euo pipefail

echo "[FIX] Fixing Raspberry Pi deployment issues..."

cd "$(dirname "$0")"

# 1. Rebuild the UI with Error Logs button
if [ -d "tebs_ui" ]; then
    echo "[FIX] Rebuilding React UI..."
    cd tebs_ui
    
    # Check if node_modules exists
    if [ ! -d "node_modules" ]; then
        echo "[FIX] Installing npm dependencies..."
        npm install
    fi
    
    # Build the UI
    echo "[FIX] Building UI..."
    npm run build
    
    cd ..
    echo "[FIX] UI rebuilt successfully"
else
    echo "[WARN] tebs_ui directory not found, skipping UI rebuild"
fi

# 2. Ensure error_logs directory exists
mkdir -p error_logs
chmod 755 error_logs

# 3. Make scripts executable
chmod +x diagnose_pi.py view_errors.py install_pi.sh start_tebs_backend_pi.sh scripts/pi_remote_setup.sh 2>/dev/null || true

echo "[FIX] All fixes applied!"
echo ""
echo "Next steps:"
echo "1. Deploy to Pi: .\deploy_to_pi.ps1 -PiUser tebs -PiHost 172.18.231.239"
echo "2. On Pi, restart backend to use new code"
