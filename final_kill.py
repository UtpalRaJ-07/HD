import paramiko

def run_ssh_cmd(host, user, password, commands):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(host, username=user, password=password)
        for cmd in commands:
            print(f"\n--- Running: {cmd} ---")
            stdin, stdout, stderr = client.exec_command(cmd, timeout=10)
            out = stdout.read().decode()
            err = stderr.read().decode()
            if out: print("OUT:", out.strip())
            if err: print("ERR:", err.strip())
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.close()

commands = [
    "pkill -9 -f 'uvicorn tebs_backend'; pkill -9 -f 'tebs_windows_app'; sleep 1; echo 'done'",
    "ps aux | grep -E 'tebs_windows|uvicorn.*tebs' | grep -v grep || echo 'All processes killed'",
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
