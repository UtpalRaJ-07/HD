# Low-Bandwidth Mode Guide

## 🎯 Purpose

Reduce USB bandwidth usage to minimize X_LINK_ERROR on Raspberry Pi with OAK-D camera.

## ✅ What Was Implemented

### Two Low-Bandwidth Options:

1. **Disable Depth Pipeline** (RECOMMENDED)
   - Saves ~50% USB bandwidth
   - RGB + Person Detection still work
   - No depth visualization
   - Environment variable: `TEBS_DISABLE_DEPTH=1`

2. **Use Grayscale RGB**
   - Saves ~66% RGB bandwidth
   - Person detection still works (neural network handles grayscale)
   - Grayscale video instead of color
   - Environment variable: `TEBS_USE_GRAYSCALE=1`

### Can Be Combined:
- Both modes together = minimum bandwidth
- Grayscale + No Depth = ~75% bandwidth reduction

## 🚀 Quick Start

### Enable Low-Bandwidth Mode (RGB Only, No Depth)

**From Windows:**
```powershell
./enable_low_bandwidth_pi.ps1
```

**From Pi:**
```bash
cd /home/tebs/human-detector
./enable_low_bandwidth_mode.sh
```

### Disable Low-Bandwidth Mode (Restore Full Mode)

**From Pi:**
```bash
cd /home/tebs/human-detector
./disable_low_bandwidth_mode.sh
```

## 📊 Bandwidth Comparison

| Mode | RGB | Depth | Bandwidth | X_LINK_ERROR Risk |
|------|-----|-------|-----------|-------------------|
| Full | Color | Yes | 100% | High |
| RGB Only | Color | No | ~50% | Medium |
| Grayscale + Depth | Gray | Yes | ~50% | Medium |
| Grayscale Only | Gray | No | ~25% | Low |

## 🔧 Manual Configuration

Edit the service file:
```bash
sudo nano /etc/systemd/system/tebs-humdetector.service
```

Add environment variables:
```ini
Environment=TEBS_DISABLE_DEPTH=1      # Disable depth pipeline
Environment=TEBS_USE_GRAYSCALE=1      # Use grayscale RGB
```

Reload and restart:
```bash
sudo systemctl daemon-reload
sudo systemctl restart tebs-humdetector.service
```

## 🧪 Testing Different Modes

Run the interactive tester:
```bash
cd /home/tebs/human-detector
./test_bandwidth_modes.sh
```

This will test all 4 modes and help you find the most stable configuration.

## ✅ What Still Works in Low-Bandwidth Mode

### RGB Only Mode (Depth Disabled):
- ✅ RGB video feed
- ✅ Person detection
- ✅ Distance estimation (from bounding box size)
- ✅ Alert system
- ✅ Recording
- ❌ Depth visualization
- ❌ Accurate depth measurements

### Grayscale Mode:
- ✅ Person detection (neural network works with grayscale)
- ✅ All other features
- ❌ Color video (grayscale instead)

## 📝 Current Status

**Low-bandwidth mode is now ENABLED on your Pi:**
- Depth pipeline: DISABLED
- RGB mode: COLOR
- Expected bandwidth reduction: ~50%

This should significantly reduce X_LINK_ERROR!

## 🎯 Recommendations

### For Stable Operation:
1. **Start with RGB Only mode** (currently enabled)
   - Test for 10-15 minutes
   - Monitor for X_LINK_ERROR in logs
   - If stable, you're done!

2. **If still getting errors:**
   - Try Grayscale + Depth mode
   - Or try Grayscale Only mode (minimum bandwidth)

3. **Best long-term solution:**
   - Get a powered USB hub
   - This will allow full mode without errors

### For Best Quality:
- Use full mode (RGB + Depth) with powered USB hub
- This gives you accurate depth measurements and color video

## 📊 Monitoring

Check if low-bandwidth mode is active:
```bash
ssh tebs@172.18.231.239
sudo journalctl -u tebs-humdetector.service | grep PLATFORM
```

Look for:
```
[PLATFORM] Depth Pipeline: DISABLED (low-bandwidth mode)
[PLATFORM] RGB Mode: GRAYSCALE (low-bandwidth)
```

## 🔄 Switching Modes

### Enable RGB Only (Recommended):
```bash
sudo nano /etc/systemd/system/tebs-humdetector.service
# Add: Environment=TEBS_DISABLE_DEPTH=1
sudo systemctl daemon-reload && sudo systemctl restart tebs-humdetector.service
```

### Enable Grayscale Only (Minimum Bandwidth):
```bash
sudo nano /etc/systemd/system/tebs-humdetector.service
# Add: Environment=TEBS_DISABLE_DEPTH=1
# Add: Environment=TEBS_USE_GRAYSCALE=1
sudo systemctl daemon-reload && sudo systemctl restart tebs-humdetector.service
```

### Restore Full Mode:
```bash
sudo nano /etc/systemd/system/tebs-humdetector.service
# Remove: Environment=TEBS_DISABLE_DEPTH=1
# Remove: Environment=TEBS_USE_GRAYSCALE=1
sudo systemctl daemon-reload && sudo systemctl restart tebs-humdetector.service
```

## 📞 Support

If you still get X_LINK_ERROR after enabling low-bandwidth mode:
1. Check Error Logs in UI (http://172.18.231.239:8000)
2. Try Grayscale Only mode (minimum bandwidth)
3. Consider getting a powered USB hub (best solution)

## 🎉 Summary

Low-bandwidth mode is now available with two options:
1. ✅ Disable Depth (saves ~50% bandwidth) - CURRENTLY ENABLED
2. ✅ Use Grayscale (saves ~66% RGB bandwidth)

Both can be combined for maximum bandwidth reduction (~75% total).

Person detection and alerts still work in all modes!
