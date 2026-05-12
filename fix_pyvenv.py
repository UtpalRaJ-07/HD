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
    "sed -i 's/include-system-site-packages = false/include-system-site-packages = true/g' /home/tebsoft/human-detector/.venv/pyvenv.cfg",
    "cat /home/tebsoft/human-detector/.venv/pyvenv.cfg",
    "DISPLAY=:0 /home/tebsoft/human-detector/start_desktop_app_pi.sh > /home/tebsoft/launcher_error2.log 2>&1 & sleep 5; kill $! 2>/dev/null || true; cat /home/tebsoft/launcher_error2.log"
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
