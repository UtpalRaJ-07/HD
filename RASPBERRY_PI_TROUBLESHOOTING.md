# Raspberry Pi Troubleshooting Guide

## Quick Diagnostic

Run this first to identify issues:

```bash
cd ~/human-detector
source .venv/bin/activate
python diagnose_pi.py
```

## Common Issues and Fixes

### Issue 1: "No OAK-D devices found"

**Symptoms:**
- `dai.Device.getAllAvailableDevices()` returns empty list
- `lsusb` doesn't show device ID `03e7:2485`

**Fixes:**
1. Check USB cable is data-capable (not charge-only)
2. Try different USB port (prefer USB 3.0 blue ports)
3. Unplug device, wait 5 seconds, plug back in
4. Check dmesg for errors: `dmesg | tail -50`
5. Try a powered USB 3.0 hub if Pi USB ports are underpowered

### Issue 2: "Pipeline startup failed" or Device crashes

**Symptoms:**
- Device connects but crashes during pipeline creation
- RuntimeError during `dai.Device(pipeline)`
- System becomes unresponsive

**Fixes:**
1. **Force USB2 mode** (already implemented in platform_config.py)
2. **Disable ExtendedDisparity** if still crashing:
   ```python
   # In platform_config.py, change:
   enable_extended_disparity=False
   ```
3. **Lower FPS** if system is overloaded:
   ```python
   # In platform_config.py, change:
   rgb_fps=6  # Lower from 8
   ```
4. **Check power supply**: Pi needs 5V 3A for OAK-D
5. **Check temperature**: `vcgencmd measure_temp` (should be < 80°C)

### Issue 3: "No frames received" or Stream freezes

**Symptoms:**
- Device starts but no RGB/depth frames arrive
- Streams work initially then freeze
- Backend shows "recovering" status

**Fixes:**
1. **USB power brownout** - Use powered USB hub
2. **Thermal throttling** - Add heatsink/fan to Pi
3. **Memory pressure** - Close other applications
4. **Check USB errors**: `dmesg | grep -i usb | tail -20`

### Issue 4: Backend starts but crashes after few minutes

**Symptoms:**
- Works initially, crashes after 2-10 minutes
- Memory usage grows over time
- System becomes sluggish

**Fixes:**
1. **Memory leak** - Restart backend periodically via systemd
2. **Thermal throttling** - Improve cooling
3. **Check memory**: `free -h` (should have >200MB free)
4. **Check logs**: `journalctl -u tebs-humdetector.service -n 200`

### Issue 5: "ExtendedDisparity" crash

**Symptoms:**
- Crash specifically when depth pipeline starts
- Error mentions "X_LINK" or "WATCHDOG"
- Works in RGB-only mode

**Fixes:**
1. **Already fixed** - MedianFilter is set to OFF in platform_config.py
2. If still crashing, disable ExtendedDisparity:
   ```python
   # In platform_config.py:
   enable_extended_disparity=False
   ```

### Issue 6: Audio/TTS not working

**Symptoms:**
- No voice alerts
- BGM doesn't play
- espeak errors

**Fixes:**
1. **Install audio packages**:
   ```bash
   sudo apt-get install espeak espeak-ng alsa-utils
   ```
2. **Test audio output**:
   ```bash
   espeak "test"
   aplay /usr/share/sounds/alsa/Front_Center.wav
   ```
3. **Check audio device**: `aplay -l`
4. **Set default audio device** in `/etc/asound.conf` if needed

### Issue 7: Service won't start automatically

**Symptoms:**
- Manual start works: `./start_tebs_backend_pi.sh`
- Service fails: `sudo systemctl status tebs-humdetector.service`

**Fixes:**
1. **Check service logs**:
   ```bash
   journalctl -u tebs-humdetector.service -n 100 --no-pager
   ```
2. **Verify paths in service file**:
   ```bash
   sudo cat /etc/systemd/system/tebs-humdetector.service
   ```
3. **Check permissions**:
   ```bash
   ls -la ~/human-detector/.venv/bin/python
   ```
4. **Reload and restart**:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl restart tebs-humdetector.service
   ```

## Platform-Specific Settings

The code now automatically detects Raspberry Pi and applies these settings:

| Setting | Windows | Raspberry Pi | Reason |
|---------|---------|--------------|--------|
| USB Mode | USB3 (auto) | USB2 (forced) | Avoid power brownouts |
| RGB FPS | 10 | 8 | Reduce CPU load |
| Subpixel | OFF | OFF | Stability |
| ExtendedDisparity | ON | ON | Better range |
| MedianFilter | OFF | OFF | CRITICAL for Pi |
| Max Restarts | 6 | 10 | More resilient |
| Restart Cooldown | 1.0s | 2.0s | Longer recovery |

## Manual Testing Steps

### 1. Test Device Detection
```bash
cd ~/human-detector
source .venv/bin/activate
python -c "import depthai as dai; print(dai.Device.getAllAvailableDevices())"
```

### 2. Test Simple Pipeline
```bash
python diagnose_pi.py
```

### 3. Test Backend API
```bash
# Terminal 1: Start backend
./start_tebs_backend_pi.sh

# Terminal 2: Test endpoints
curl http://localhost:8000/api/health
curl http://localhost:8000/api/status
curl -X POST http://localhost:8000/api/monitor/start
```

### 4. Test from Another Machine
```bash
# From your laptop/desktop on same network
curl http://<pi-ip>:8000/api/health
# Open in browser: http://<pi-ip>:8000/stream/rgb.mjpg
```

## Performance Optimization

### Reduce CPU Usage
1. Lower FPS in `platform_config.py`: `rgb_fps=6`
2. Disable depth if not needed: `enable_depth=False` in build_graph()
3. Close unnecessary services: `sudo systemctl stop bluetooth`

### Reduce Memory Usage
1. Disable swap if using SD card: `sudo swapoff -a`
2. Reduce GPU memory: Add `gpu_mem=128` to `/boot/config.txt`
3. Close desktop environment: Use Lite OS or `sudo systemctl stop lightdm`

### Improve Stability
1. Use quality power supply (5V 3A minimum)
2. Use powered USB 3.0 hub for OAK-D
3. Add heatsink and fan to Pi
4. Use quality SD card (Class 10 or better)
5. Enable watchdog: `sudo apt-get install watchdog`

## Getting Help

If issues persist after trying these fixes:

1. **Collect diagnostic info**:
   ```bash
   python diagnose_pi.py > diagnostic_output.txt
   dmesg > dmesg_output.txt
   journalctl -u tebs-humdetector.service -n 500 > service_logs.txt
   ```

2. **Check system resources**:
   ```bash
   top -b -n 1 > top_output.txt
   free -h > memory_output.txt
   vcgencmd measure_temp > temp_output.txt
   ```

3. **Share these files** when asking for help

## Emergency Recovery

If system becomes completely unresponsive:

1. **Hard reboot**: Unplug power, wait 10 seconds, plug back in
2. **Disable auto-start**:
   ```bash
   sudo systemctl disable tebs-humdetector.service
   ```
3. **Test manually** to identify issue
4. **Re-enable** once fixed:
   ```bash
   sudo systemctl enable tebs-humdetector.service
   ```
