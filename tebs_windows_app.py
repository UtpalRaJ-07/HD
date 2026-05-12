import atexit
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import webview


ROOT_DIR = Path(__file__).resolve().parent
UI_DIR = ROOT_DIR / "tebs_ui"
DIST_INDEX = UI_DIR / "dist" / "index.html"
HEALTH_URL = "http://127.0.0.1:8000/api/health"


def run_command(command: list[str], cwd: Path) -> None:
    exec_command = command.copy()
    if os.name == "nt" and exec_command and exec_command[0].lower() == "npm":
        exec_command[0] = "npm.cmd"
    result = subprocess.run(exec_command, cwd=cwd, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(exec_command)}")


def ensure_frontend_build() -> None:
    # On Pi/Linux deployment, dist is pre-built; skip npm build
    if os.name != "nt":
        if (UI_DIR / "dist" / "index.html").exists():
            print("[APP] Using pre-built UI assets...")
            return
    
    # On Windows/development, build from source
    if not (UI_DIR / "node_modules").exists():
        print("[APP] Installing UI dependencies...")
        run_command(["npm", "install"], cwd=UI_DIR)

    print("[APP] Building UI assets...")
    run_command(["npm", "run", "build"], cwd=UI_DIR)


def wait_for_backend(timeout_s: float = 25.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(HEALTH_URL, timeout=1.5) as resp:
                if resp.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.25)

    raise RuntimeError("Backend did not become healthy in time")


def main() -> int:
    ensure_frontend_build()

    backend_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "tebs_backend:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        cwd=ROOT_DIR,
    )

    def cleanup() -> None:
        if backend_proc.poll() is None:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                backend_proc.kill()

    atexit.register(cleanup)

    try:
        wait_for_backend()
    except Exception as exc:
        cleanup()
        print(f"[ERR] {exc}")
        return 1

    window = webview.create_window(
        title="TEBS HUMDETECTOR",
        url="http://127.0.0.1:8000/",
        width=1520,
        height=940,
        min_size=(1100, 700),
    )

    def _on_closed() -> None:
        cleanup()

    window.events.closed += _on_closed
    gui = "edgechromium" if os.name == "nt" else "gtk"
    webview.start(gui=gui)
    cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
