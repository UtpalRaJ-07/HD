# Raspberry Pi Deployment Fixes

## Critical Issues Identified

### 1. ExtendedDisparity + MedianFilter Crash (CRITICAL)
**Location**: `detect.py` line ~270, `tebs_backend.py` (build_graph function)
**Problem**: ExtendedDisparity crashes MyriadX on Pi unless MedianFilter is OFF
**Status**: Already fixed in code with `setMedianFilter(dai.MedianFilter.MEDIAN_OFF)`

### 2. USB Power/Speed Negotiation
**Location**: `detect.py` line ~570, `tebs_backend.py` line ~830
**Problem**: 
- Windows: Can handle USB3 negotiation gracefully
- Pi: May brownout or fail if USB3 power (900mA) isn't available
- Current code tries USB3 first, then falls back to USB2

**Fix Applied**: Force USB2 mode on Pi to avoid power issues
    
### 3. Depth Pipeline Instability on Pi
**Problem**: The stereo depth pipeline is more fragile on Pi's ARM processor
**Solution**: Implement RGB+NN fallback mode when depth fails

### 4. Missing Platform Detection
**Problem**: Code doesn't detect Pi vs Windows and adjust accordingly
**Solution**: Add platform detection and Pi-specific optimizations

## Recommended Fixes

### Fix 1: Add Platform Detection Module
Create a new file to detect platform and apply appropriate settings.

### Fix 2: Modify detect.py for Pi Compatibility
- Force USB2 mode on Pi
- Reduce resolution if needed
- Add better error recovery

### Fix 3: Modify tebs_backend.py for Pi Compatibility
- Same USB2 forcing
- Better fallback to RGB-only mode
- Improved restart logic

### Fix 4: Update Installation Scripts
- Add Pi-specific dependency checks
- Verify USB power availability
- Test camera before full install

## Testing Checklist
- [ ] Test on Pi with USB2 forced
- [ ] Test depth pipeline fallback
- [ ] Test RGB-only mode
- [ ] Verify auto-restart works
- [ ] Check memory usage over time
- [ ] Test with different USB ports
