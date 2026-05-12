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

script_content = """#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    echo "Virtual environment not found. Run ./install_pi.sh first."
    exit 1
fi

# Fix WebKitGTK hardware acceleration graphical glitches on Raspberry Pi
export WEBKIT_DISABLE_COMPOSITING_MODE=1
export LIBGL_ALWAYS_SOFTWARE=1
export WEBKIT_DISABLE_DMABUF_RENDERER=1

source .venv/bin/activate
exec python tebs_windows_app.py
"""

commands = [
    "cat > /home/tebsoft/human-detector/start_desktop_app_pi.sh <<'EOF'\n" + script_content + "\nEOF",
    "cat /home/tebsoft/human-detector/start_desktop_app_pi.sh"
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
