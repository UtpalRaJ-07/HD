# OAK-D Lite Person Distance Alert (Windows)

This project detects people with OAK-D Lite and speaks an alert when someone is within a danger distance.

## TEBS HUMDETECTOR Modern UI (React + 3D + Live RGB/Depth)

### Native Windows App (No Browser Tab)

Run the modern UI in a native desktop window:

```powershell
start_tebs_windows_app.bat
```

This starts:

- FastAPI backend (`tebs_backend.py`)
- Native desktop window host (`tebs_windows_app.py` via pywebview)

If the window does not open, install/update Microsoft Edge WebView2 Runtime and re-run.

Phase 1 implementation is now available with:

- Modern React control desk UI
- Live RGB stream (main panel)
- Live depth stream (inset panel)
- Live status and logs via WebSocket
- 3D depth point cloud view using Three.js
- Backend API (FastAPI) for start/stop/config/device actions

### Start modern stack

1. Install Python deps (same venv):

```powershell
pip install -r requirements.txt
```

1. Install frontend deps (first time only):

```powershell
cd tebs_ui
npm install
cd ..
```

1. Launch backend + frontend:

```powershell
start_tebs_modern_app.bat
```

1. Open:

- Frontend UI: <http://127.0.0.1:5173>
- Backend API: <http://127.0.0.1:8000>

### New files

- `tebs_backend.py`: FastAPI runtime with monitor control + streams
- `tebs_ui/`: React + Vite + Three.js app
- `start_tebs_modern_app.bat`: one-command launcher for modern stack

## Desktop Controller (Recommended)

You can run everything from a simple desktop UI instead of typing commands each time.

Start desktop app:

```powershell
start_desktop_app.bat
```

From the desktop UI you can:

- Start/stop the safety monitor
- Change alert distance, confidence, cooldown, and depth view range
- Enable/disable voice alert
- Run device check
- Launch official DepthAI camera test

## 1) Hardware check

- Connect OAK-D Lite to a USB 3.0 port (blue port preferred).
- Use a good USB-C data cable (not charge-only).

## 2) Install dependencies (Windows PowerShell)

From this project folder:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install_windows.ps1
```

Recommended for stable OAK-D runtime (Python 3.11):

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install_windows_py311.ps1
```

Optional flags:

```powershell
# use a custom venv folder
.\install_windows_py311.ps1 -VenvPath .venv311

# recreate the venv from scratch
.\install_windows_py311.ps1 -Recreate
```

If you must run on Python 3.13 (unsafe, may crash with DepthAI), set this before start:

```powershell
$env:TEBS_ALLOW_UNSUPPORTED_DEPTHAI = "1"
```

If script execution is blocked, run once in current terminal:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

## 3) Activate environment

```powershell
.\.venv\Scripts\Activate.ps1
```

## 4) Test SDK and device

```powershell
python -c "import depthai as dai; print('DepthAI OK:', dai.__version__)"
```

Optional device info:

```powershell
python -m depthai
```

## 5) Run detector

```powershell
python detect.py --alert-distance 3
```

Live app view:

- Left panel: RGB camera with person boxes and distance text.
- Right panel: depth heatmap view.
- Bottom bar: scan/audio/person count/nearest distance/risk state.

Keyboard controls:

- `s` : start/stop human checking
- `m` : mute/unmute alerts
- `h` : show/hide help text
- `q` or `Esc` : quit

Useful options:

- `--alert-distance 3` : alert if person is 3 meters or closer
- `--confidence 0.5` : detection confidence threshold
- `--cooldown 2.5` : seconds between voice alerts
- `--no-audio` : disable voice output

## 6) Expected behavior

- Preview window opens with boxes on detected persons.
- Distance in meters is shown on each person.
- Voice warning triggers when nearest person is at or below configured distance.
- Press `q` to quit.

## Quick troubleshooting

- OAK-D not detected: try another USB 3.0 port/cable and close apps that may use camera.
- Blob/model download issue: check internet access (first run downloads model blob).
- No voice output: test with `python detect.py --no-audio` to verify detection path first.
- Low FPS: increase `--confidence` or reduce background processes.

## Raspberry Pi Deployment (Ready)

You can now deploy directly from Windows to Raspberry Pi with one command.

Quick start:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\deploy_to_pi.ps1 -PiUser pi -PiHost 192.168.1.50
```

With auto-start backend service:

```powershell
.\deploy_to_pi.ps1 -PiUser pi -PiHost 192.168.1.50 -InstallService
```

Detailed guide:

- `DEPLOY_PI.md`

Supporting files:

- `deploy_to_pi.ps1` (Windows deploy + remote setup trigger)
- `scripts/pi_remote_setup.sh` (remote install dependencies + optional systemd)
- `start_tebs_backend_pi.sh` (manual backend start on Pi)
- `install_pi.sh` (manual local setup option on Pi)
