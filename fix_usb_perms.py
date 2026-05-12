import paramiko

def run_ssh_cmd(host, user, password, commands):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(host, username=user, password=password)
        for cmd in commands:
            print(f"\n--- Running: {cmd} ---")
            stdin, stdout, stderr = client.exec_command(cmd, timeout=15)
            out = stdout.read().decode()
            err = stderr.read().decode()
            if out: print("OUT:", out.strip())
            if err: print("ERR:", err.strip())
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.close()

commands = [
    # 1. Check if DepthAI udev rules exist
    "ls -la /etc/udev/rules.d/*depthai* /etc/udev/rules.d/*luxonis* /etc/udev/rules.d/*03e7* 2>/dev/null || echo 'NO UDEV RULES FOUND'",
    
    # 2. Check current USB device permissions
    "ls -la /dev/bus/usb/001/003 2>/dev/null || echo 'device not at 003'",
    
    # 3. Check if user is in plugdev group
    "groups tebsoft",
    
    # 4. Install the udev rules for DepthAI
    """echo 'SUBSYSTEM=="usb", ATTRS{idVendor}=="03e7", MODE="0666"' | sudo tee /etc/udev/rules.d/80-movidius.rules""",
    
    # 5. Reload udev
    "sudo udevadm control --reload-rules && sudo udevadm trigger && echo 'udev reloaded'",
    
    # 6. Reset only the OAK-D USB port
    "sudo usbreset 03e7:2485 2>/dev/null || echo 'usbreset not available, trying manual reset'",
    
    # 7. Manual USB unbind/rebind for the OAK-D
    """for dev in /sys/bus/usb/devices/*; do
        if [ -f "$dev/idVendor" ] && [ "$(cat $dev/idVendor 2>/dev/null)" = "03e7" ]; then
            devname=$(basename $dev)
            echo "Found OAK-D at $devname, resetting..."
            echo "$devname" | sudo tee /sys/bus/usb/drivers/usb/unbind 2>/dev/null
            sleep 2
            echo "$devname" | sudo tee /sys/bus/usb/drivers/usb/bind 2>/dev/null
            echo "Reset done"
        fi
    done""",
    
    # 8. Wait and check device is back
    "sleep 3; lsusb | grep 03e7",
    
    # 9. Check permissions after udev reload
    "ls -la /dev/bus/usb/001/ | tail -5",
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
