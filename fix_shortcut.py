import paramiko

def run_ssh_cmd(host, user, password, commands):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        print(f"Connecting to {host}...")
        client.connect(host, username=user, password=password)
        for cmd in commands:
            print(f"Running: {cmd}")
            stdin, stdout, stderr = client.exec_command(cmd)
            out = stdout.read().decode()
            err = stderr.read().decode()
            if out: print("OUT:", out)
            if err: print("ERR:", err)
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.close()

commands = [
    "rm -f /home/tebsoft/Desktop/TEBS-Human-Detector.desktop /home/tebsoft/.local/share/applications/tebs-humdetector.desktop",
    """cat > /home/tebsoft/.local/share/applications/tebs-humdetector.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=TEBS Human Detector
Exec=/home/tebsoft/human-detector/start_desktop_app_pi.sh
Icon=camera-video
Terminal=false
EOF""",
    "cp /home/tebsoft/.local/share/applications/tebs-humdetector.desktop /home/tebsoft/Desktop/TEBS-Human-Detector.desktop",
    "chmod +x /home/tebsoft/.local/share/applications/tebs-humdetector.desktop /home/tebsoft/Desktop/TEBS-Human-Detector.desktop",
    "file /home/tebsoft/.local/share/applications/tebs-humdetector.desktop /home/tebsoft/Desktop/TEBS-Human-Detector.desktop",
    "cat /home/tebsoft/Desktop/TEBS-Human-Detector.desktop"
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
