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
    # 1. Check what detect.py currently has
    "grep 'from_zoo' /home/tebsoft/human-detector/detect.py",
    # 2. Check if the blob is already cached
    "ls -la /home/tebsoft/.cache/blobconverter/ 2>/dev/null || echo 'No cache dir'",
    # 3. Check if tebs_backend.py has its own from_zoo call
    "grep 'from_zoo' /home/tebsoft/human-detector/tebs_backend.py || echo 'No from_zoo in backend'",
    # 4. Kill all running instances
    "pkill -f 'tebs_windows_app.py' 2>/dev/null; pkill -f 'uvicorn tebs_backend' 2>/dev/null; sleep 1; echo 'Killed all'",
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
