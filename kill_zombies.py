import paramiko

def run_ssh_cmd(host, user, password, commands):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(host, username=user, password=password)
        for cmd in commands:
            print(f"\n--- Running: {cmd} ---")
            client.exec_command(cmd)
            print(f"Executed: {cmd}")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.close()

commands = [
    "pkill -f 'uvicorn tebs_backend:app'",
    "pkill -f 'tebs_windows_app.py'"
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
