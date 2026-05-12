# UI Error Logs Guide

## Overview

Error logs are now integrated directly into the web UI! No need to run command-line scripts - you can view all errors right in your browser.

## How to Access

### 1. Open the Web UI
```
http://localhost:8000          # On same machine
http://<pi-ip>:8000            # From another machine on network
```

### 2. Click "Error Logs" Button
Located in the Control Desk section, next to "Saved Clips" and "Settings"

## Features

### Error Summary
When you open Error Logs, you'll see:
- **Session ID** - Current error logging session
- **Total Errors** - Number of errors logged
- **Location** - Where error log files are stored

### Error List
Each error shows:
- **Filename** - Error log file name with timestamp
- **Size** - File size in KB
- **Date/Time** - When the error occurred
- **View Details** button - Click to see full error

### No Errors State
If no errors have occurred, you'll see:
```
✓ No errors logged
System is running smoothly!
```

### View Error Details
Click "View Details" on any error to see:
- Full error report
- Error type and message
- Complete traceback
- System information
- Context (what was happening)
- Configuration details

### Copy to Clipboard
When viewing an error, click "Copy to Clipboard" to copy the entire error report for sharing.

## Example Workflow

### Scenario: Something Goes Wrong

1. **Notice Issue**
   - Monitor stops working
   - Camera not detected
   - Unexpected behavior

2. **Check Error Logs**
   - Click "Error Logs" button
   - See list of errors

3. **View Latest Error**
   - Click "View Details" on most recent error
   - Read the error message and context

4. **Share for Help**
   - Click "Copy to Clipboard"
   - Paste into email/chat when asking for help

## What You'll See in an Error

### Error Report Structure
```
ERROR REPORT
================================================================================
Timestamp: 2024-04-23 14:30:22
Session ID: 20240423_143022
Error Number: 1

CONTEXT:
OAK-D device startup attempt 1/3

ERROR:
Type: RuntimeError
Message: Failed to find device after booting, error message: X_LINK_DEVICE_NOT_FOUND

TRACEBACK:
[Full Python traceback here]

SYSTEM INFO:
  platform: Linux
  is_raspberry_pi: True
  depthai_version: 2.24.0
  usb_devices: [USB device list]

ADDITIONAL INFO:
  platform: Pi
  usb_mode: USB2
  rgb_fps: 8
  confidence: 0.35
================================================================================
```

### Key Information to Look For

1. **Error Type** - What kind of error (RuntimeError, ValueError, etc.)
2. **Error Message** - Specific error description
3. **Context** - What was being attempted
4. **System Info** - Platform, versions, USB devices
5. **Additional Info** - Configuration at time of error

## Common Errors You Might See

### 1. Device Not Found
```
RuntimeError: Failed to find device after booting, 
error message: X_LINK_DEVICE_NOT_FOUND
```
**Fix**: Check USB cable, try different port, use powered hub

### 2. USB Communication Error
```
RuntimeError: Failed to communicate with device, 
error message: X_LINK_COMMUNICATION_NOT_OPEN
```
**Fix**: Check power supply, use powered hub, check cable quality

### 3. Pipeline Creation Error
```
RuntimeError: Node StereoDepth failed to initialize
```
**Fix**: Already handled by platform_config.py, but may need to disable ExtendedDisparity

## Benefits of UI Error Logs

### Before (Command Line)
```bash
# SSH to Pi
ssh pi@192.168.1.50

# Navigate to directory
cd ~/human-detector

# Activate environment
source .venv/bin/activate

# View errors
python view_errors.py latest

# Export for sharing
python view_errors.py export
```

### After (Web UI)
1. Open browser
2. Click "Error Logs"
3. Click "View Details"
4. Click "Copy to Clipboard"

**Much faster and easier!**

## Tips

### Check Errors Regularly
- After any crash or unexpected behavior
- Before asking for help
- To track patterns over time

### Copy Full Error When Asking for Help
- Click "View Details" on the error
- Click "Copy to Clipboard"
- Paste into your support request
- Includes all necessary context

### No Errors is Good!
- If you see "No errors logged", everything is working well
- Errors only appear when something actually goes wrong

### Errors Persist Across Sessions
- Error logs are saved to disk
- They remain even after restarting the backend
- You can review historical errors

## API Access (Advanced)

If you prefer API access:

### Get Error Summary
```bash
curl http://localhost:8000/api/errors/summary
```

### Get Specific Error
```bash
curl http://localhost:8000/api/errors/error_20240423_143022_001.txt
```

## Troubleshooting the UI

### "Error Logs" button doesn't work
- Check backend is running
- Check browser console for errors
- Try refreshing the page

### Error list is empty but you know errors occurred
- Check error_logs/ directory exists
- Verify backend has write permissions
- Check backend logs for error logger initialization

### Can't copy error to clipboard
- Try selecting text manually and copying
- Check browser clipboard permissions
- Use API endpoint as fallback

## Summary

Error logs in the UI make troubleshooting much easier:
- ✅ No command-line needed
- ✅ View errors in browser
- ✅ One-click copy for sharing
- ✅ Works from any device on network
- ✅ Real-time error tracking
- ✅ Easy to check if system is healthy

Just click "Error Logs" button and you're done!
