"""Revert config and add MEDIAN_OFF to fix ExtendedDisparity crash."""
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

# Update detect.py
test_script = """
import re

with open('/home/tebs/human-detector/detect.py', 'r') as f:
    content = f.read()

# Revert to good depth settings
content = re.sub(r'OAKD_SAFE_LR_CHECK\s*=\s*False', 'OAKD_SAFE_LR_CHECK = True', content)
content = re.sub(r'OAKD_SAFE_NN_SHAVES\s*=\s*2', 'OAKD_SAFE_NN_SHAVES = 4', content)
content = re.sub(r'OAKD_SAFE_NN_THREADS\s*=\s*1', 'OAKD_SAFE_NN_THREADS = 2', content)

# Fix ExtendedDisparity
old_ext = "stereo.setExtendedDisparity(False)"
new_ext = "stereo.setExtendedDisparity(True)\\n        stereo.setMedianFilter(dai.MedianFilter.MEDIAN_OFF)"
content = content.replace(old_ext, new_ext)

with open('/home/tebs/human-detector/detect.py', 'w') as f:
    f.write(content)
print('Updated detect.py for median filter fix')
"""

print("=== APPLYING FIX ===")
run_cmd(f"python3 -c \"{test_script}\"")

print("\n=== RESTARTING SERVICE ===")
run_cmd("sudo systemctl restart tebs-humdetector.service")

import time
time.sleep(12)
print("\n=== LOGS AFTER 12s ===")
run_cmd("journalctl -u tebs-humdetector.service -n 30 --no-pager")

client.close()
