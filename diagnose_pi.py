#!/usr/bin/env python3
"""Diagnostic script for Raspberry Pi OAK-D deployment issues."""
import sys
import subprocess
from pathlib import Path

def print_section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")

def run_command(cmd, description):
    """Run a shell command and print output."""
    print(f"[CHECK] {description}")
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print(f"  [STDERR] {result.stderr}")
        if result.returncode != 0:
            print(f"  [ERROR] Command failed with code {result.returncode}")
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        print(f"  [ERROR] Command timed out")
        return False
    except Exception as e:
        print(f"  [ERROR] {e}")
        return False

def main():
    print_section("RASPBERRY PI OAK-D DIAGNOSTIC")
    
    # 1. Platform Detection
    print_section("1. Platform Detection")
    try:
        from platform_config import PLATFORM_CONFIG, print_platform_info
        print_platform_info()
    except ImportError as e:
        print(f"[ERROR] Cannot import platform_config: {e}")
        print("Make sure platform_config.py is in the same directory")
    
    # 2. Python Environment
    print_section("2. Python Environment")
    print(f"Python version: {sys.version}")
    print(f"Python executable: {sys.executable}")
    
    # 3. System Info
    print_section("3. System Information")
    run_command("uname -a", "Kernel version")
    run_command("cat /proc/cpuinfo | grep 'Model\\|Hardware\\|Revision' | head -3", "CPU info")
    run_command("free -h", "Memory info")
    run_command("df -h .", "Disk space")
    
    # 4. USB Devices
    print_section("4. USB Devices")
    run_command("lsusb", "USB devices list")
    run_command("lsusb -t", "USB device tree")
    
    # 5. DepthAI Installation
    print_section("5. DepthAI Installation")
    try:
        import depthai as dai
        print(f"[OK] DepthAI version: {dai.__version__}")
        print(f"[OK] DepthAI location: {dai.__file__}")
    except ImportError as e:
        print(f"[ERROR] Cannot import depthai: {e}")
        print("Run: pip install -r requirements.txt")
        return 1
    
    # 6. OAK-D Device Detection
    print_section("6. OAK-D Device Detection")
    try:
        import depthai as dai
        devices = dai.Device.getAllAvailableDevices()
        if devices:
            print(f"[OK] Found {len(devices)} OAK-D device(s):")
            for i, dev in enumerate(devices):
                print(f"  Device {i+1}: {dev}")
        else:
            print("[ERROR] No OAK-D devices found!")
            print("\nTroubleshooting steps:")
            print("1. Check USB cable is data-capable (not charge-only)")
            print("2. Try different USB port (prefer USB 3.0 blue ports)")
            print("3. Unplug device, wait 5 seconds, plug back in")
            print("4. Check 'lsusb' output for device ID 03e7:2485 (OAK-D)")
            print("5. Check dmesg for USB errors: dmesg | tail -50")
    except Exception as e:
        print(f"[ERROR] Device detection failed: {e}")
    
    # 7. Required System Packages
    print_section("7. Required System Packages")
    packages = [
        "python3-venv",
        "python3-pip",
        "libopenblas-dev",
        "libjpeg-dev",
        "libavcodec-dev",
        "espeak",
        "ffmpeg"
    ]
    for pkg in packages:
        run_command(f"dpkg -l | grep {pkg}", f"Check {pkg}")
    
    # 8. Audio System
    print_section("8. Audio System")
    run_command("aplay -l", "Audio playback devices")
    run_command("which espeak", "Espeak installation")
    
    # 9. Virtual Environment
    print_section("9. Virtual Environment")
    venv_path = Path(".venv")
    if venv_path.exists():
        print(f"[OK] Virtual environment exists at: {venv_path.absolute()}")
        python_path = venv_path / "bin" / "python"
        if python_path.exists():
            print(f"[OK] Python executable: {python_path}")
        else:
            print(f"[ERROR] Python executable not found in venv")
    else:
        print("[ERROR] Virtual environment not found")
        print("Run: python3 -m venv .venv")
    
    # 10. Test Simple Pipeline
    print_section("10. Test Simple Pipeline")
    print("[TEST] Attempting to create a minimal OAK-D pipeline...")
    try:
        import depthai as dai
        pipeline = dai.Pipeline()
        cam = pipeline.create(dai.node.ColorCamera)
        cam.setPreviewSize(300, 300)
        cam.setResolution(dai.ColorCameraProperties.SensorResolution.THE_1080_P)
        cam.setFps(8)
        
        xout = pipeline.create(dai.node.XLinkOut)
        xout.setStreamName("preview")
        cam.preview.link(xout.input)
        
        print("[TEST] Creating device with USB2 mode...")
        device = dai.Device(pipeline, maxUsbSpeed=dai.UsbSpeed.HIGH)
        print("[OK] Device created successfully!")
        
        print("[TEST] Getting output queue...")
        q = device.getOutputQueue("preview", maxSize=2, blocking=False)
        print("[OK] Queue created!")
        
        print("[TEST] Waiting for first frame (timeout 5s)...")
        import time
        deadline = time.time() + 5.0
        got_frame = False
        while time.time() < deadline:
            frame = q.tryGet()
            if frame is not None:
                print("[OK] Received frame!")
                got_frame = True
                break
            time.sleep(0.1)
        
        if not got_frame:
            print("[ERROR] No frame received within 5 seconds")
            print("This indicates a camera communication issue")
        
        device.close()
        print("[OK] Device closed cleanly")
        
    except Exception as e:
        print(f"[ERROR] Pipeline test failed: {e}")
        print("\nThis error suggests:")
        print("- USB power issue (try powered USB hub)")
        print("- USB cable issue (try different cable)")
        print("- Device firmware issue (try different USB port)")
        print("- System resource issue (check 'free -h' for memory)")
    
    print_section("DIAGNOSTIC COMPLETE")
    print("\nIf you see errors above, address them before running the main app.")
    print("Common fixes:")
    print("1. Use a powered USB 3.0 hub if Pi USB ports are underpowered")
    print("2. Use a high-quality USB-C data cable (not charge-only)")
    print("3. Ensure Pi has adequate power supply (5V 3A recommended)")
    print("4. Try different USB ports on the Pi")
    print("5. Reboot the Pi if USB subsystem is in bad state")
    
    # Check for error logs
    print_section("ERROR LOGS CHECK")
    error_log_dir = Path("error_logs")
    if error_log_dir.exists():
        error_files = list(error_log_dir.glob("error_*.txt"))
        if error_files:
            print(f"[FOUND] {len(error_files)} error log file(s) in {error_log_dir}")
            print("\nRecent errors:")
            for error_file in sorted(error_files, key=lambda p: p.stat().st_mtime, reverse=True)[:5]:
                mtime = error_file.stat().st_mtime
                from datetime import datetime
                mtime_str = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                print(f"  - {error_file.name} ({mtime_str})")
            print(f"\nTo view an error: cat {error_log_dir}/error_*.txt")
            print(f"To share errors: zip -r errors.zip {error_log_dir}/")
        else:
            print("[OK] No error logs found (no errors occurred yet)")
    else:
        print("[OK] No error log directory (no errors occurred yet)")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
