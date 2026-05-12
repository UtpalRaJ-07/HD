import paramiko
import time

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

commands = [
    # Force kill ALL python processes (the app and backend)
    "kill -9 4333 4863 4865 4886 4889 2>/dev/null; sleep 1; echo 'force killed'",
    # Double check nothing remains
    "ps aux | grep -E 'tebs_windows_app|uvicorn.*tebs_backend' | grep -v grep || echo 'All clear'",
    # Also patch detect.py to use local blob as primary, online as fallback
    """python3 -c "
import pathlib
p = pathlib.Path('/home/tebsoft/human-detector/detect.py')
code = p.read_text()
old = 'nn.setBlobPath(from_zoo(name=\"mobilenet-ssd\", shaves=OAKD_SAFE_NN_SHAVES, version=\"2021.4\"))'
new = '''blob_local = Path(__file__).resolve().parent / \"mobilenet-ssd.blob\"
    if blob_local.exists():
        nn.setBlobPath(str(blob_local))
    else:
        nn.setBlobPath(from_zoo(name=\"mobilenet-ssd\", shaves=OAKD_SAFE_NN_SHAVES, version=\"2021.4\"))'''
code = code.replace(old, new)
p.write_text(code)
print('Patched detect.py to use local blob first')
" """,
    "grep -A4 'blob_local' /home/tebsoft/human-detector/detect.py",
]

run_ssh_cmd("172.18.231.123", "tebsoft", "Tebs@2025", commands)
