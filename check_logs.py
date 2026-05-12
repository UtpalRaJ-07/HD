import paramiko

def run_ssh_cmd(host, user, password, commands):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(host, username=user, password=password)
        for cmd in commands:
            print(f"\n--- Running: {cmd} ---")
            stdin, stdout, stderr = client.exec_command(cmd)
            out = stdout.read().decode()
            err = stderr.read().decode()
            if out: print("OUT:", out.strip())
            if err: print("ERR:", err.strip())
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.close()

commands = [
    "ps aux | grep python",
    "cat /home/tebsoft/human-detector/logs/app.log | tail -n 30 || echo 'No app.log'",
    "cat /home/tebsoft/launcher_error.log || echo 'No launcher_error.log'"
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
