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

# Use the local blob file directly — no internet needed at all
commands = [
    # Replace the from_zoo line with a direct local path to the pre-cached blob
    r"""sed -i 's|nn.setBlobPath(from_zoo(name="mobilenet-ssd", shaves=OAKD_SAFE_NN_SHAVES, version="2021.4"))|nn.setBlobPath(str(Path(__file__).resolve().parent / "mobilenet-ssd.blob"))|' /home/tebsoft/human-detector/detect.py""",
    "sed -n '170,180p' /home/tebsoft/human-detector/detect.py",
    # Confirm the blob file exists
    "ls -la /home/tebsoft/human-detector/mobilenet-ssd.blob",
    # Confirm no processes running
    "ps aux | grep -E 'tebs_windows|uvicorn.*tebs' | grep -v grep || echo 'All clear - ready to launch'",
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
