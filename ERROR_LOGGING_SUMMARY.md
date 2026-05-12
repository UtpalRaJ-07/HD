# Error Logging System - Summary

## What Was Added

Comprehensive error logging system that captures every error with full context, making it easy to diagnose issues and share error details.

## New Files Created

1. **error_logger.py** - Core error logging system
2. **view_errors.py** - Command-line tool to view/export errors
3. **ERROR_LOGGING_GUIDE.md** - Complete guide for using error logs

## Files Modified

1. **detect.py** - Added error logging to all exception handlers
2. **tebs_backend.py** - Added error logging to backend runtime
3. **diagnose_pi.py** - Added error log checking
4. **PI_QUICK_REFERENCE.txt** - Added error viewing commands

## How It Works

### Automatic Error Capture

Every error is automatically logged with:
- Full traceback
- System information (OS, Python, DepthAI version, USB devices)
- Context (what was happening)
- Configuration and state
- Timestamp and session ID

### Error Log Files

Location: `error_logs/`

Each error creates:
- `error_YYYYMMDD_HHMMSS_NNN.txt` - Human-readable
- `error_YYYYMMDD_HHMMSS_NNN.json` - Machine-readable

### Example Error Log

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

## Quick Commands

### View Latest Error
```bash
python view_errors.py latest
```

### List All Errors
```bash
python view_errors.py list
```

### Export All Errors (for sharing)
```bash
python view_errors.py export --output all_errors.txt
```

### View Error Statistics
```bash
python view_errors.py stats
```

### Check Errors in Diagnostic
```bash
python diagnose_pi.py
# Shows error logs at the end
```

## API Endpoints

### Get Error Summary
```bash
curl http://localhost:8000/api/errors/summary
```

### Get Specific Error
```bash
curl http://localhost:8000/api/errors/error_20240423_143022_001.txt
```

## When to Use

### After Any Crash
```bash
python view_errors.py latest
```
This shows exactly what went wrong.

### Before Asking for Help
```bash
python view_errors.py export --output all_errors.txt
```
Share `all_errors.txt` - it contains all error details.

### To Track Patterns
```bash
python view_errors.py stats
```
Shows which errors occur most frequently.

## What Gets Logged

### Device Startup Errors
- USB connection failures
- Pipeline creation errors
- Device initialization failures
- Each retry attempt

### Runtime Errors
- Communication failures
- Frame timeout
- Pipeline crashes
- Unexpected exceptions

### System Context
- Platform (Windows/Pi)
- Python version
- DepthAI version
- USB devices
- Configuration values

## Privacy

Error logs contain:
- ✅ System information
- ✅ Error messages and tracebacks
- ✅ Configuration values
- ❌ NO personal data
- ❌ NO video/image content
- ❌ NO credentials or API keys

Safe to share when asking for help!

## Integration

### In detect.py
```python
from error_logger import log_error, get_error_logger

# Initialize at startup
error_logger = get_error_logger()

# Log errors automatically
try:
    device = dai.Device(pipeline)
except Exception as e:
    log_error(e, context="Creating device", additional_info={...})
    raise
```

### In tebs_backend.py
```python
from error_logger import log_error, get_error_logger

# Initialize in AppRuntime.__init__
self.error_logger = get_error_logger()

# Log errors in exception handlers
except Exception as exc:
    log_error(exc, context="Runtime failure", additional_info={...})
```

## Benefits

1. **Easy Troubleshooting** - See exactly what went wrong
2. **Better Support** - Share complete error details easily
3. **Pattern Detection** - Identify recurring issues
4. **No Manual Work** - Errors logged automatically
5. **Complete Context** - System info, config, state included

## Example Workflow

### User Reports Issue

1. **User runs diagnostic**:
   ```bash
   python diagnose_pi.py
   ```
   Shows: "Found 3 error log(s)"

2. **User exports errors**:
   ```bash
   python view_errors.py export --output all_errors.txt
   ```

3. **User shares file**:
   - Attach `all_errors.txt` to support request
   - Or paste content of latest error

4. **Developer analyzes**:
   - Sees exact error type
   - Sees system configuration
   - Sees what was attempted
   - Can provide specific fix

### Before Error Logging
```
User: "It's not working on Pi"
Dev: "What error do you see?"
User: "Something about USB"
Dev: "Can you run these 10 commands and send output?"
[Multiple back-and-forth messages]
```

### After Error Logging
```
User: "It's not working on Pi"
User: [Attaches all_errors.txt]
Dev: "I see the issue - USB power brownout. Use powered hub."
[Issue resolved quickly]
```

## Maintenance

### Clean Old Logs
```bash
# Remove logs older than 30 days
find error_logs/ -name "error_*" -mtime +30 -delete
```

### Check Disk Usage
```bash
du -sh error_logs/
```

### Backup Important Errors
```bash
cp error_logs/error_*.txt ~/error_backups/
```

## Summary

The error logging system makes troubleshooting dramatically easier by:
- Capturing every error automatically
- Including complete context
- Making it easy to view and share errors
- Providing API access to error logs
- Integrating with diagnostic tools

No more guessing what went wrong - every error is documented with full details!
