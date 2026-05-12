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
    "sed -i 's/nn.setBlobPath(from_zoo(name=\"mobilenet-ssd\", shaves=OAKD_SAFE_NN_SHAVES))/nn.setBlobPath(from_zoo(name=\"mobilenet-ssd\", shaves=OAKD_SAFE_NN_SHAVES, version=\"2021.4\"))/g' /home/tebsoft/human-detector/detect.py",
    "grep 'from_zoo' /home/tebsoft/human-detector/detect.py"
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
