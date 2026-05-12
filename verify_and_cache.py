import paramiko

def run_ssh_cmd(host, user, password, commands):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(host, username=user, password=password)
        for cmd in commands:
            print(f"\n--- Running: {cmd} ---")
            stdin, stdout, stderr = client.exec_command(cmd, timeout=30)
            out = stdout.read().decode()
            err = stderr.read().decode()
            if out: print("OUT:", out.strip())
            if err: print("ERR:", err.strip())
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.close()

commands = [
    # Check that detect.py on Pi has the fix
    "grep -n 'from_zoo' /home/tebsoft/human-detector/detect.py",
    # Check tebs_backend.py on Pi for the url fix
    "grep -n 'url=' /home/tebsoft/human-detector/tebs_windows_app.py",
    # Verify all python processes are dead
    "ps aux | grep -E 'tebs|uvicorn' | grep -v grep || echo 'No running processes'",
    # Copy blob to project dir as local fallback so it never needs internet
    "cp /home/tebsoft/.cache/blobconverter/mobilenet-ssd_openvino_2021.4_3shave.blob /home/tebsoft/human-detector/mobilenet-ssd.blob",
    "ls -la /home/tebsoft/human-detector/mobilenet-ssd.blob",
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
