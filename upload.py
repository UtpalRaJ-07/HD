"""Upload detect.py to Pi and restart service."""
import sys
import paramiko

host = "172.18.231.239"
user = "tebs"
password = "Tebs@2025"

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(host, username=user, password=password, timeout=15)

def run_cmd(cmd):
    print(f"\n>>> {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd)
    out = stdout.read().decode("utf-8", errors="replace").strip()
    if out: print(out)

sftp = client.open_sftp()
sftp.put(r"d:\human detector\detect.py", "/home/tebs/human-detector/detect.py")
sftp.close()
print("Upload successful.")

print("\n=== RESTARTING SERVICE ===")
run_cmd("sudo systemctl restart tebs-humdetector.service")

client.close()
