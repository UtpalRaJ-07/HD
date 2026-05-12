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
    # Kill any remaining app processes
    "pkill -9 -f 'tebs_windows_app'; pkill -9 -f 'uvicorn tebs_backend'; sleep 1; echo 'killed'",
    # Find the OAK-D USB device
    "lsusb | grep -i 'movidius\\|luxonis\\|03e7'",
    # Reset all USB ports to free the stuck device
    "for port in /sys/bus/usb/devices/*/authorized; do echo 0 | sudo tee $port > /dev/null 2>&1; done; sleep 2; for port in /sys/bus/usb/devices/*/authorized; do echo 1 | sudo tee $port > /dev/null 2>&1; done; echo 'USB reset done'",
    # Wait and check if device comes back
    "sleep 2; lsusb | grep -i 'movidius\\|luxonis\\|03e7'",
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
