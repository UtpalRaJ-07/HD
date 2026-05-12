# Raspberry Pi Deployment Guide

This guide deploys the project from Windows to a Raspberry Pi and prepares dependencies for OAK-D testing.

## 1. Requirements

- Raspberry Pi OS (Bullseye/Bookworm)
- SSH enabled on Pi
- OAK-D connected to USB 3 port on Pi
- Windows machine with OpenSSH client (`ssh`, `scp`)

## 2. One-command deploy from Windows

Run this in PowerShell from project root:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\deploy_to_pi.ps1 -PiUser <pi-username> -PiHost <pi-ip-address>
```

Example:

```powershell
.\deploy_to_pi.ps1 -PiUser pi -PiHost 192.168.1.50
```

Install and enable auto-start service too:

```powershell
.\deploy_to_pi.ps1 -PiUser pi -PiHost 192.168.1.50 -InstallService
```

Optional custom path/port:

```powershell
.\deploy_to_pi.ps1 -PiUser pi -PiHost 192.168.1.50 -SshPort 22 -RemoteDir /home/pi/human-detector
```

## 3. Verify on Raspberry Pi

SSH into Pi:

```bash
ssh pi@192.168.1.50
cd ~/human-detector
source .venv/bin/activate
python -c "import depthai as dai; print('DepthAI:', dai.__version__); print('Devices:', dai.Device.getAllAvailableDevices())"
```

## 4. Start backend and test

Manual start:

```bash
cd ~/human-detector
./start_tebs_backend_pi.sh
```

From your laptop/browser on same network:

- Health: `http://<pi-ip>:8000/api/health`
- Status: `http://<pi-ip>:8000/api/status`
- API: `http://<pi-ip>:8000`
- RGB stream: `http://<pi-ip>:8000/stream/rgb.mjpg`
- Depth stream: `http://<pi-ip>:8000/stream/depth.mjpg`

## 5. If service mode enabled

```bash
sudo systemctl status tebs-humdetector.service
sudo systemctl restart tebs-humdetector.service
journalctl -u tebs-humdetector.service -n 200 --no-pager
```

## 6. Notes

- Frontend Vite dev server is not required on Pi for camera validation; backend APIs and streams are enough for testing OAK-D.
- You can open the frontend from another machine and point it to Pi backend if needed.
- Re-run deploy command anytime after local code changes.
