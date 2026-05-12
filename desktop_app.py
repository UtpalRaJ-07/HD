import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk


APP_TITLE = "HUMAN DETECTOR"


class OakDesktopApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("HUMAN DETECTOR")

        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = max(980, int(screen_w * 0.85))
        height = max(640, int(screen_h * 0.85))
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(980, 640)

        self.project_dir = Path(__file__).resolve().parent
        venv_python = self.project_dir / ".venv" / "Scripts" / "python.exe"
        self.python_exe = str(venv_python if venv_python.exists() else Path(sys.executable))

        self.detect_proc: subprocess.Popen | None = None
        self.cam_test_proc: subprocess.Popen | None = None
        self.user_stop_requested = False
        self.log_queue: queue.Queue[str] = queue.Queue()

        self.alert_distance_var = tk.StringVar(value="3.0")
        self.confidence_var = tk.StringVar(value="0.35")
        self.cooldown_var = tk.StringVar(value="2.5")
        self.max_depth_var = tk.StringVar(value="8.0")
        self.audio_enabled_var = tk.BooleanVar(value=True)

        self.status_var = tk.StringVar(value="Ready")
        self.status_color_var = tk.StringVar(value="#2a7f2a")

        self._setup_styles()
        self._build_ui()
        self.root.after(120, self._drain_log_queue)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_styles(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        bg = "#f2f4f7"
        panel = "#ffffff"

        self.root.configure(bg=bg)
        style.configure("TFrame", background=bg)
        style.configure("TLabelframe", background=panel)
        style.configure("TLabelframe.Label", background=panel, font=("Segoe UI", 11, "bold"))
        style.configure("TLabel", background=bg, font=("Segoe UI", 11))
        style.configure("Banner.TLabel", background=bg, font=("Segoe UI", 16, "bold"))
        style.configure("Small.TLabel", background=bg, font=("Segoe UI", 10))
        style.configure("Field.TEntry", font=("Segoe UI", 11))
        style.configure("Primary.TButton", font=("Segoe UI", 11, "bold"), padding=(12, 8))
        style.configure("Secondary.TButton", font=("Segoe UI", 11), padding=(12, 8))
        style.configure("StatusValue.TLabel", background=bg, font=("Segoe UI", 11, "bold"))

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=14)
        main.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main, text="HUMAN DETECTOR", style="Banner.TLabel").pack(anchor=tk.W, pady=(0, 8))

        ttk.Label(
            main,
            text="Safety monitor controller for OAK-D Lite",
            style="Small.TLabel",
        ).pack(anchor=tk.W, pady=(0, 10))

        controls = ttk.LabelFrame(main, text="Controls", padding=10)
        controls.pack(fill=tk.X)

        self._add_labeled_entry(controls, "Alert Distance (m)", self.alert_distance_var, 0)
        self._add_labeled_entry(controls, "Confidence (0-1)", self.confidence_var, 1)
        self._add_labeled_entry(controls, "Cooldown (s)", self.cooldown_var, 2)
        self._add_labeled_entry(controls, "Max Depth View (m)", self.max_depth_var, 3)

        audio_cb = ttk.Checkbutton(
            controls,
            text="Enable Voice Alerts",
            variable=self.audio_enabled_var,
        )
        audio_cb.grid(row=0, column=2, padx=(24, 0), pady=8, sticky=tk.W)

        buttons = ttk.Frame(controls)
        buttons.grid(row=1, column=2, rowspan=3, padx=(24, 0), sticky=tk.NW)

        self.start_btn = ttk.Button(
            buttons,
            text="Start Monitor",
            style="Primary.TButton",
            command=self.start_monitor,
        )
        self.start_btn.pack(fill=tk.X, pady=(0, 6))

        self.stop_btn = ttk.Button(
            buttons,
            text="Stop Monitor",
            style="Secondary.TButton",
            command=self.stop_monitor,
            state=tk.DISABLED,
        )
        self.stop_btn.pack(fill=tk.X, pady=(0, 6))

        self.check_btn = ttk.Button(
            buttons,
            text="Check Device",
            style="Secondary.TButton",
            command=self.check_device,
        )
        self.check_btn.pack(fill=tk.X, pady=(0, 6))

        self.cam_test_btn = ttk.Button(
            buttons,
            text="Run Camera Test",
            style="Secondary.TButton",
            command=self.run_cam_test,
        )
        self.cam_test_btn.pack(fill=tk.X)

        self.clear_logs_btn = ttk.Button(
            buttons,
            text="Clear Logs",
            style="Secondary.TButton",
            command=self.clear_logs,
        )
        self.clear_logs_btn.pack(fill=tk.X, pady=(6, 0))

        for i in range(4):
            controls.columnconfigure(i, weight=1 if i == 1 else 0)

        status_frame = ttk.Frame(main)
        status_frame.pack(fill=tk.X, pady=(10, 6))
        ttk.Label(status_frame, text="Status:", font=("Segoe UI", 11, "bold")).pack(side=tk.LEFT)
        self.status_value_label = ttk.Label(
            status_frame,
            textvariable=self.status_var,
            style="StatusValue.TLabel",
            foreground=self.status_color_var.get(),
        )
        self.status_value_label.pack(side=tk.LEFT, padx=(8, 0))

        logs = ttk.LabelFrame(main, text="Logs", padding=8)
        logs.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(
            logs,
            height=24,
            wrap=tk.WORD,
            bg="#0f172a",
            fg="#e2e8f0",
            insertbackground="#e2e8f0",
            font=("Consolas", 11),
        )
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.log_text.configure(state=tk.DISABLED)

        scrollbar = ttk.Scrollbar(logs, orient=tk.VERTICAL, command=self.log_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.configure(yscrollcommand=scrollbar.set)

        help_line = (
            "Note: Detection window controls are in the OpenCV window: "
            "q=quit, s=scan on/off, m=audio on/off, h=help"
        )
        ttk.Label(main, text=help_line, style="Small.TLabel").pack(fill=tk.X, pady=(8, 0))

    def _add_labeled_entry(self, parent, label: str, var: tk.StringVar, row: int) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky=tk.W, pady=8)
        ttk.Entry(parent, textvariable=var, width=14, style="Field.TEntry").grid(row=row, column=1, sticky=tk.W, pady=8)

    def clear_logs(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _set_status(self, text: str, color: str) -> None:
        self.status_var.set(text)
        self.status_color_var.set(color)
        self.status_value_label.configure(foreground=color)

    def _append_log(self, text: str) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _enqueue_reader(self, stream, prefix: str) -> None:
        for line in iter(stream.readline, ""):
            line = line.rstrip("\n")
            if line:
                self.log_queue.put(f"[{prefix}] {line}")
        stream.close()

    def _drain_log_queue(self) -> None:
        while not self.log_queue.empty():
            self._append_log(self.log_queue.get_nowait())
        self.root.after(120, self._drain_log_queue)

    def _validated_float(self, value: str, field_name: str) -> float:
        try:
            return float(value)
        except ValueError as exc:
            raise ValueError(f"Invalid value for {field_name}: {value}") from exc

    def _build_detect_command(self) -> list[str]:
        alert_distance = self._validated_float(self.alert_distance_var.get(), "alert distance")
        confidence = self._validated_float(self.confidence_var.get(), "confidence")
        cooldown = self._validated_float(self.cooldown_var.get(), "cooldown")
        max_depth = self._validated_float(self.max_depth_var.get(), "max depth")

        cmd = [
            self.python_exe,
            "-u",
            "detect.py",
            "--alert-distance",
            str(alert_distance),
            "--confidence",
            str(confidence),
            "--cooldown",
            str(cooldown),
            "--max-depth",
            str(max_depth),
        ]
        if not self.audio_enabled_var.get():
            cmd.append("--no-audio")
        return cmd

    def start_monitor(self) -> None:
        if self.detect_proc and self.detect_proc.poll() is None:
            messagebox.showinfo(APP_TITLE, "Monitor is already running.")
            return
        if self.cam_test_proc and self.cam_test_proc.poll() is None:
            messagebox.showwarning(
                APP_TITLE,
                "Camera test is running. Close camera test first, then start monitor.",
            )
            return

        try:
            cmd = self._build_detect_command()
        except ValueError as exc:
            messagebox.showerror(APP_TITLE, str(exc))
            return

        self._append_log(f"[APP] Starting monitor: {' '.join(cmd)}")
        self._set_status("Starting monitor...", "#a16207")
        self.user_stop_requested = False

        try:
            self.detect_proc = subprocess.Popen(
                cmd,
                cwd=self.project_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"Failed to start monitor: {exc}")
            self._set_status("Start failed", "#b91c1c")
            return

        threading.Thread(
            target=self._enqueue_reader,
            args=(self.detect_proc.stdout, "OUT"),
            daemon=True,
        ).start()
        threading.Thread(
            target=self._enqueue_reader,
            args=(self.detect_proc.stderr, "ERR"),
            daemon=True,
        ).start()
        threading.Thread(target=self._watch_process, daemon=True).start()

        self.start_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.NORMAL)
        self.cam_test_btn.configure(state=tk.DISABLED)
        self._set_status("Monitor running", "#15803d")

    def _watch_process(self) -> None:
        if not self.detect_proc:
            return
        code = self.detect_proc.wait()
        if self.user_stop_requested:
            self.log_queue.put(f"[APP] Monitor stopped by user (code {code})")
        else:
            self.log_queue.put(f"[APP] Monitor exited with code {code}")
        self.root.after(0, self._on_monitor_stopped)

    def _on_monitor_stopped(self) -> None:
        self.start_btn.configure(state=tk.NORMAL)
        self.stop_btn.configure(state=tk.DISABLED)
        self.cam_test_btn.configure(state=tk.NORMAL)
        self._set_status("Monitor stopped", "#334155")

    def stop_monitor(self) -> None:
        if not self.detect_proc or self.detect_proc.poll() is not None:
            self._on_monitor_stopped()
            return

        self._append_log("[APP] Stopping monitor...")
        self.user_stop_requested = True
        self.detect_proc.terminate()
        self._set_status("Stopping...", "#a16207")

    def _run_short_command(self, cmd: list[str], title: str) -> None:
        self._append_log(f"[APP] Running: {' '.join(cmd)}")
        try:
            result = subprocess.run(
                cmd,
                cwd=self.project_dir,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"{title} failed: {exc}")
            return

        if result.stdout.strip():
            for line in result.stdout.splitlines():
                self._append_log(f"[OUT] {line}")
        if result.stderr.strip():
            for line in result.stderr.splitlines():
                self._append_log(f"[ERR] {line}")

        status_color = "#15803d" if result.returncode == 0 else "#b91c1c"
        self._set_status(f"{title} done (code {result.returncode})", status_color)

    def check_device(self) -> None:
        cmd = [
            self.python_exe,
            "-c",
            "import depthai as dai; ds=dai.Device.getAllAvailableDevices(); print('DepthAI', dai.__version__); print('Device count', len(ds)); print(ds)",
        ]
        self._run_short_command(cmd, "Device check")

    def run_cam_test(self) -> None:
        if self.detect_proc and self.detect_proc.poll() is None:
            messagebox.showwarning(
                APP_TITLE,
                "Monitor is running. Stop monitor first, then run camera test.",
            )
            return
        if self.cam_test_proc and self.cam_test_proc.poll() is None:
            messagebox.showinfo(APP_TITLE, "Camera test is already running.")
            return

        cmd = [self.python_exe, "-m", "depthai_cli.cam_test", "-show"]
        self._append_log("[APP] Launching official camera test window...")
        try:
            self.cam_test_proc = subprocess.Popen(cmd, cwd=self.project_dir)
            self._set_status("Camera test launched", "#0f766e")
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"Camera test failed: {exc}")

    def _on_close(self) -> None:
        if self.detect_proc and self.detect_proc.poll() is None:
            if not messagebox.askyesno(APP_TITLE, "Monitor is running. Stop and exit?"):
                return
            self.user_stop_requested = True
            self.detect_proc.terminate()
        if self.cam_test_proc and self.cam_test_proc.poll() is None:
            self.cam_test_proc.terminate()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    OakDesktopApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
