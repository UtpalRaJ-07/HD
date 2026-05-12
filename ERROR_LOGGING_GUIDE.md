# Error Logging Guide

## Overview

The system now includes comprehensive error logging that captures every error with full context, making it easy to diagnose issues and share error details when asking for help.

## What Gets Logged

Every error is logged with:
- **Timestamp** - When the error occurred
- **Error Type** - Exception class name (RuntimeError, ValueError, etc.)
- **Error Message** - The actual error message
- **Full Traceback** - Complete stack trace
- **System Info** - Platform, Python version, DepthAI version, USB devices
- **Context** - What was happening when the error occurred
- **Additional Info** - Relevant configuration and state

## Error Log Location

All errors are saved to: `error_logs/`

Each error creates two files:
- `error_YYYYMMDD_HHMMSS_NNN.txt` - Human-readable format
- `error_YYYYMMDD_HHMMSS_NNN.json` - Machine-readable format

## Viewing Error Logs

### Method 1: Command Line Tool

```bash
# List all errors
python view_errors.py list

# View the latest error
python view_errors.py latest

# View a specific error
python view_errors.py view error_20240423_143022_001.txt

# Show error statistics
python view_errors.py stats

# Export all errors to a single file for sharing
python view_errors.py export --output all_errors.txt
```

### Method 2: Direct File Access

```bash
# List error logs
ls -lh error_logs/

# View latest error
cat error_logs/error_*.txt | tail -100

# View specific error
cat error_logs/error_20240423_143022_001.txt
```

### Method 3: API Endpoint (when backend is running)

```bash
# Get error summary
curl http://localhost:8000/api/errors/summary

# Get specific error log
curl http://localhost:8000/api/errors/error_20240423_143022_001.txt
```

## Example Error Log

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
Traceback (most recent call last):
  File "/home/pi/human-detector/detect.py", line 570, in main
    device = dai.Device(pipeline, maxUsbSpeed=dai.UsbSpeed.HIGH)
RuntimeError: Failed to find device after booting, error message: X_LINK_DEVICE_NOT_FOUND

SYSTEM INFO:
  platform: Linux
  platform_release: 6.1.21-v8+
  architecture: aarch64
  processor: 
  python_version: 3.11.2
  is_raspberry_pi: True
  depthai_version: 2.24.0
  usb_devices: Bus 001 Device 003: ID 03e7:2485 Intel Movidius MyriadX

ADDITIONAL INFO:
  platform: Pi
  usb_mode: USB2
  rgb_fps: 8
  confidence: 0.35
  attempt: 1

================================================================================
To share this error:
1. Copy this entire file
2. Or share: error_logs/error_20240423_143022_001.txt
================================================================================
```

## Sharing Errors for Help

### Quick Method (Single Error)
```bash
# View latest error
python view_errors.py latest

# Copy the output and share it
```

### Complete Method (All Errors)
```bash
# Export all errors to a single file
python view_errors.py export --output all_errors.txt

# Share the all_errors.txt file
```

### On Raspberry Pi (via SSH)
```bash
# Export errors
python view_errors.py export --output all_errors.txt

# Copy to your local machine
scp pi@192.168.1.50:~/human-detector/all_errors.txt .
```

## Common Error Patterns

### 1. Device Not Found
```
RuntimeError: Failed to find device after booting, error message: X_LINK_DEVICE_NOT_FOUND
```
**Cause**: OAK-D not detected on USB
**Fix**: Check USB cable, try different port, use powered hub

### 2. USB Communication Error
```
RuntimeError: Failed to communicate with device, error message: X_LINK_COMMUNICATION_NOT_OPEN
```
**Cause**: USB communication lost during operation
**Fix**: Check power supply, use powered hub, check USB cable quality

### 3. Pipeline Creation Error
```
RuntimeError: Node StereoDepth failed to initialize
```
**Cause**: Pipeline configuration incompatible with hardware
**Fix**: Already handled by platform_config.py, but may need to disable ExtendedDisparity

### 4. Memory Error
```
MemoryError: Unable to allocate memory
```
**Cause**: Insufficient RAM on Raspberry Pi
**Fix**: Close other applications, reduce FPS, disable depth pipeline

## Automatic Error Logging

Errors are automatically logged in these situations:

1. **Device Startup Failures**
   - Each retry attempt is logged
   - Includes USB mode, platform, configuration

2. **Runtime Communication Errors**
   - Lost connection to device
   - Frame timeout
   - Pipeline crashes

3. **Unexpected Exceptions**
   - Any unhandled exception in main loop
   - Includes full system state

## Error Log Retention

- Error logs are kept indefinitely
- Each session creates a new set of logs
- Session ID format: `YYYYMMDD_HHMMSS`
- Clean up old logs manually if needed:
  ```bash
  # Remove logs older than 7 days
  find error_logs/ -name "error_*.txt" -mtime +7 -delete
  find error_logs/ -name "error_*.json" -mtime +7 -delete
  ```

## Integration with Diagnostic Tool

The diagnostic tool (`diagnose_pi.py`) now checks for error logs:

```bash
python diagnose_pi.py
```

At the end, it will show:
- Number of error logs found
- Most recent errors
- How to view them

## API Endpoints

### Get Error Summary
```bash
GET /api/errors/summary
```

Response:
```json
{
  "ok": true,
  "session_id": "20240423_143022",
  "error_count": 3,
  "log_directory": "/home/pi/human-detector/error_logs",
  "errors": [
    {
      "filename": "error_20240423_143022_001.txt",
      "path": "/home/pi/human-detector/error_logs/error_20240423_143022_001.txt",
      "size": 2048,
      "modified": 1713880222.5
    }
  ]
}
```

### Get Specific Error Log
```bash
GET /api/errors/error_20240423_143022_001.txt
```

Response:
```json
{
  "ok": true,
  "filename": "error_20240423_143022_001.txt",
  "content": "ERROR REPORT\n...",
  "size": 2048,
  "modified": 1713880222.5
}
```

## Troubleshooting the Error Logger

### Error logs not being created
- Check write permissions: `ls -ld error_logs/`
- Check disk space: `df -h`
- Verify error_logger.py is imported correctly

### Can't view error logs
- Check file exists: `ls error_logs/`
- Check file permissions: `ls -l error_logs/error_*.txt`
- Try viewing with cat: `cat error_logs/error_*.txt`

### Too many error logs
- Clean up old logs: `rm error_logs/error_*.txt`
- Or keep only recent: `find error_logs/ -name "error_*.txt" -mtime +7 -delete`

## Best Practices

1. **Always check error logs after a crash**
   ```bash
   python view_errors.py latest
   ```

2. **Export errors before asking for help**
   ```bash
   python view_errors.py export --output all_errors.txt
   ```

3. **Include error logs in bug reports**
   - Attach `all_errors.txt`
   - Or paste the latest error log

4. **Check error patterns**
   ```bash
   python view_errors.py stats
   ```
   This shows which errors occur most frequently

5. **Clean up old logs periodically**
   ```bash
   # Keep only last 30 days
   find error_logs/ -name "error_*" -mtime +30 -delete
   ```

## Privacy Note

Error logs may contain:
- System information (OS, Python version)
- USB device IDs
- File paths
- Configuration values

They do NOT contain:
- Personal data
- Video/image content
- Network credentials
- API keys

It's safe to share error logs when asking for help.
