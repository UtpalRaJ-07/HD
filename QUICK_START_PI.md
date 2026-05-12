# Quick Start: Deploy to Raspberry Pi

## Prerequisites

- Raspberry Pi (3B+, 4, or 5) with Raspberry Pi OS
- OAK-D Lite camera
- SSH enabled on Pi
- Windows machine with this project

## Step 1: Deploy from Windows

```powershell
# Open PowerShell in project directory
Set-ExecutionPolicy -Scope Process Bypass

# Deploy to Pi (replace with your Pi's IP)
.\deploy_to_pi.ps1 -PiUser pi -PiHost 192.168.1.50

# Or with auto-start service
.\deploy_to_pi.ps1 -PiUser pi -PiHost 192.168.1.50 -InstallService
```

## Step 2: SSH to Pi and Run Diagnostic

```bash
# SSH to your Pi
ssh pi@192.168.1.50

# Go to project directory
cd ~/human-detector

# Activate virtual environment
source .venv/bin/activate

# Run diagnostic (IMPORTANT!)
python diagnose_pi.py
```

**Look for**:
- ✅ "Raspberry Pi: True"
- ✅ "USB Mode: USB2 (forced)"
- ✅ "Found X OAK-D device(s)"
- ✅ "[OK] Received frame!"

## Step 3: Start Backend

### Option A: Manual Start (for testing)
```bash
cd ~/human-detector
./start_tebs_backend_pi.sh
```

### Option B: Service (auto-start on boot)
```bash
# Check service status
sudo systemctl status tebs-humdetector.service

# View logs
journalctl -u tebs-humdetector.service -n 100 --no-pager

# Restart if needed
sudo systemctl restart tebs-humdetector.service
```

## Step 4: Test from Browser

Open on your laptop/desktop (same network as Pi):

- Health: `http://<pi-ip>:8000/api/health`
- Status: `http://<pi-ip>:8000/api/status`
- RGB Stream: `http://<pi-ip>:8000/stream/rgb.mjpg`
- Depth Stream: `http://<pi-ip>:8000/stream/depth.mjpg`

## Troubleshooting

### Issue: "No OAK-D devices found"

**Quick Fixes**:
1. Check USB cable (must be data cable, not charge-only)
2. Try different USB port on Pi
3. Unplug OAK-D, wait 5 seconds, plug back in
4. Check: `lsusb | grep 03e7`

### Issue: "Pipeline startup failed"

**Quick Fixes**:
1. Use powered USB 3.0 hub (Pi USB may be underpowered)
2. Check Pi power supply (need 5V 3A minimum)
3. Lower FPS in `platform_config.py`: `rgb_fps=6`
4. Check temperature: `vcgencmd measure_temp` (should be < 80°C)

### Issue: Backend crashes after few minutes

**Quick Fixes**:
1. Check memory: `free -h` (need >200MB free)
2. Add heatsink/fan to Pi
3. Close other applications
4. Check logs: `journalctl -u tebs-humdetector.service -n 200`

## Full Troubleshooting Guide

See `RASPBERRY_PI_TROUBLESHOOTING.md` for complete guide with all issues and fixes.

## What's Different on Pi vs Windows?

| Feature | Windows | Raspberry Pi |
|---------|---------|--------------|
| USB Mode | USB3 (auto) | USB2 (forced) |
| FPS | 10 | 8 |
| Stability | Excellent | Good (with fixes) |
| Power Needs | Standard | 5V 3A + powered hub recommended |

## Key Files

- `platform_config.py` - Automatic Pi detection and settings
- `diagnose_pi.py` - Diagnostic tool
- `RASPBERRY_PI_TROUBLESHOOTING.md` - Complete troubleshooting guide
- `FIXES_APPLIED.md` - Technical details of all fixes

## Getting Help

1. Run diagnostic: `python diagnose_pi.py > diagnostic.txt`
2. Collect logs: `journalctl -u tebs-humdetector.service -n 500 > logs.txt`
3. Check system: `dmesg | tail -50 > dmesg.txt`
4. Share these files when asking for help

## Success Indicators

✅ Diagnostic shows "Raspberry Pi: True"
✅ Diagnostic shows "Found 1 OAK-D device(s)"
✅ Diagnostic shows "[OK] Received frame!"
✅ Backend API responds: `curl http://localhost:8000/api/health`
✅ RGB stream works in browser
✅ No crashes for 10+ minutes

If all above pass, your Pi deployment is working correctly!
