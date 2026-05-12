import asyncio
import base64
import importlib
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from datetime import datetime
from dataclasses import asdict, dataclass
from pathlib import Path
from queue import Queue
from typing import Any, Dict, List, Optional, Tuple

import cv2
import depthai as dai
import numpy as np
import requests
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.responses import FileResponse as StaticFileResponse
from pydantic import BaseModel, Field

try:
    import winsound
except Exception:  # pragma: no cover
    winsound = None

try:
    rr = importlib.import_module("rerun")
except Exception:  # pragma: no cover
    rr = None

from detect import (
    AlertBgmController,
    ALERT_BGM_PATH,
    OAKD_SAFE_LR_CHECK,
    OAKD_SAFE_NN_SHAVES,
    OAKD_SAFE_NN_THREADS,
    OAKD_SAFE_RGB_FPS,
    PERSON_LABEL_ID,
    StableDistanceFilter,
    build_graph,
    color_for_distance,
    estimate_distance_from_bbox,
    estimate_distance_m,
    init_tts,
    resolve_alert_bgm_path,
    speak_alert,
    to_depth_vis,
)
from platform_config import PLATFORM_CONFIG, print_platform_info
from error_logger import log_error, get_error_logger


@dataclass
class RuntimeConfig:
    alert_distance: float = 3.0
    confidence: float = 0.35
    cooldown: float = 2.5
    max_depth: float = 8.0
    audio_enabled: bool = True
    recordings_dir: str = ""
    cloud_api_base_url: str = "https://cylinderyasset.tebs.co.in"


class ConfigPayload(BaseModel):
    alert_distance: float = Field(default=3.0, ge=0.2, le=30.0)
    confidence: float = Field(default=0.35, ge=0.1, le=0.99)
    cooldown: float = Field(default=2.5, ge=0.1, le=30.0)
    max_depth: float = Field(default=8.0, ge=1.0, le=20.0)
    audio_enabled: bool = True
    recordings_dir: str = Field(default="", max_length=300)
    cloud_api_base_url: str = Field(default="https://cylinderyasset.tebs.co.in", max_length=300)


class RecordingStartPayload(BaseModel):
    filename: Optional[str] = Field(default=None, max_length=120)


class AppRuntime:
    def __init__(self) -> None:
        self.config = RuntimeConfig()
        self.running = False
        self.starting = False
        self.startup_error: Optional[str] = None
        self.last_start_request_ts: Optional[float] = None
        self.first_frame_ts: Optional[float] = None
        self.scan_enabled = True
        self.stop_event = threading.Event()
        self.thread: Optional[threading.Thread] = None

        self.frame_lock = threading.Lock()
        self.rgb_jpeg: Optional[bytes] = None
        self.depth_jpeg: Optional[bytes] = None
        self.rgb_frame_ts: Optional[float] = None
        self.depth_frame_ts: Optional[float] = None

        self.last_status: Dict[str, Any] = {
            "scan": "OFF",
            "persons": 0,
            "nearest": None,
            "state": "idle",
            "message": "Ready",
            "ts": time.time(),
        }
        self.log_queue: "Queue[str]" = Queue()
        
        # Initialize error logger AFTER log_queue
        self.error_logger = get_error_logger()
        self._log(f"[APP] Error logging enabled: {self.error_logger.log_dir}")
        
        self.depth_points: List[List[float]] = []
        self.depth_summary: Dict[str, Optional[float]] = {
            "valid_count": 0,
            "min_m": None,
            "median_m": None,
            "max_m": None,
        }

        self.recording_lock = threading.Lock()
        self.recording_active = False
        self.recording_writer: Optional[cv2.VideoWriter] = None
        self.recording_path: Optional[Path] = None
        self.recording_fps = 15.0
        self.recording_state = "idle"
        self.recording_session_dir: Optional[Path] = None
        self.recording_rgb_path: Optional[Path] = None
        self.recording_rrd_path: Optional[Path] = None
        self.recording_rrd_ready = False
        self.compatibility_error: Optional[str] = None

    def set_config(self, payload: ConfigPayload) -> None:
        self.config.alert_distance = payload.alert_distance
        self.config.confidence = payload.confidence
        self.config.cooldown = payload.cooldown
        self.config.max_depth = payload.max_depth
        self.config.audio_enabled = payload.audio_enabled
        self.config.recordings_dir = payload.recordings_dir.strip()
        self.config.cloud_api_base_url = payload.cloud_api_base_url.strip()

    def _get_runtime_guard_error(self) -> Optional[str]:
        allow_unsupported = os.environ.get("TEBS_ALLOW_UNSUPPORTED_DEPTHAI", "").strip() == "1"
        if allow_unsupported:
            return None

        has_legacy_mobilenet = hasattr(dai, "node") and hasattr(dai.node, "MobileNetDetectionNetwork")
        if not has_legacy_mobilenet:
            depthai_ver = getattr(dai, "__version__", "unknown")
            return (
                f"Installed depthai ({depthai_ver}) is incompatible with this app. "
                "Use depthai>=2.24,<3 in the active environment."
            )

        # DepthAI native stability on Python 3.13 is inconsistent on Windows for some devices.
        if sys.version_info >= (3, 13):
            return (
                "DepthAI monitor is disabled on Python 3.13 for stability. "
                "Use Python 3.11/3.12, or set TEBS_ALLOW_UNSUPPORTED_DEPTHAI=1 to force start."
            )
        return None

    def start(self) -> bool:
        if self.running or self.starting:
            return True

        guard_error = self._get_runtime_guard_error()
        if guard_error is not None:
            self.compatibility_error = guard_error
            self.startup_error = guard_error
            self.starting = False
            self.running = False
            self._update_status("error", "Runtime compatibility check failed")
            self._log(f"[ERR] {guard_error}")
            return False

        self.compatibility_error = None
        self.stop_event.clear()
        self.scan_enabled = True
        self.starting = True
        self.startup_error = None
        self.first_frame_ts = None
        self.last_start_request_ts = time.time()
        with self.frame_lock:
            self.rgb_jpeg = None
            self.depth_jpeg = None
            self.rgb_frame_ts = None
            self.depth_frame_ts = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return True

    def stop(self) -> None:
        self.starting = False
        if not self.running:
            self.stop_recording()
            return
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join(timeout=3.0)
        self.stop_recording()

    def toggle_scan(self) -> bool:
        self.scan_enabled = not self.scan_enabled
        self._log(f"[APP] Scan {'ON' if self.scan_enabled else 'OFF'}")
        return self.scan_enabled

    def _log(self, text: str) -> None:
        self.log_queue.put(text)

    def _latest_packet(self, output_queue):
        packet = output_queue.tryGet()
        if packet is None:
            return None

        # Drain backlog so runtime reacts to newest data.
        while True:
            newer = output_queue.tryGet()
            if newer is None:
                return packet
            packet = newer

    def _default_recordings_dir(self) -> Path:
        return Path(__file__).resolve().parent / "HUMDETECTOR"

    def resolve_recordings_dir(self) -> Path:
        configured = (self.config.recordings_dir or "").strip()
        if configured:
            base = Path(configured).expanduser()
            path = base if base.is_absolute() else (Path.cwd() / base)
        else:
            path = self._default_recordings_dir()
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _sanitize_filename(self, raw: str) -> str:
        name = (raw or "").strip()
        if not name:
            raise RuntimeError("Filename cannot be empty")
        if Path(name).name != name:
            raise RuntimeError("Invalid filename")
        if any(ch in name for ch in ('/', '\\\\', ':', '*', '?', '"', '<', '>', '|')):
            raise RuntimeError("Filename has unsupported characters")
        return name

    def _build_cloud_upload_urls(self) -> List[str]:
        base = (self.config.cloud_api_base_url or "").strip()
        if not base:
            raise RuntimeError("Cloud API URL is not configured")

        clean_base = base.rstrip("/")
        lowered = clean_base.lower()

        explicit = (
            "/api/video/uploadvideo",
            "/api/video/uploadzipfile",
        )
        if any(lowered.endswith(suffix) for suffix in explicit):
            primary = clean_base
        else:
            primary = f"{clean_base}/api/Video/UploadZipFile"

        # Keep UploadVideo as fallback for compatibility with older API hosts.
        legacy = f"{clean_base}/api/Video/UploadVideo"
        urls: List[str] = [primary]
        if primary.lower() != legacy.lower():
            urls.append(legacy)
        return urls

    def _capture_date_from_session(self, session_name: str) -> str:
        # Expected session format: humdetector_YYYYMMDD_HHMMSS
        parts = session_name.split("_")
        if len(parts) >= 3:
            date_raw = parts[-2]
            time_raw = parts[-1]
            if len(date_raw) == 8 and len(time_raw) == 6 and date_raw.isdigit() and time_raw.isdigit():
                return f"{date_raw[0:4]}-{date_raw[4:6]}-{date_raw[6:8]}T{time_raw[0:2]}:{time_raw[2:4]}:{time_raw[4:6]}"
        return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    def _create_session_zip(self, session_dir: Path) -> Path:
        if not session_dir.exists() or not session_dir.is_dir():
            raise RuntimeError("Recording session not found")
        zip_path = session_dir.with_suffix(".zip")
        with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(session_dir.rglob("*")):
                if item.is_file():
                    zf.write(item, item.relative_to(session_dir))
        return zip_path

    def _persist_cloud_url(self, session_dir: Path, cloud_link: str) -> Path:
        url_file = session_dir / "cloud_upload_url.txt"
        url_file.write_text(cloud_link + "\n", encoding="utf-8")
        return url_file

    def upload_session_to_cloud(self, session_name: str) -> Dict[str, Any]:
        safe_name = self._sanitize_filename(session_name)
        session_dir = self.resolve_recordings_dir() / safe_name
        if not session_dir.exists() or not session_dir.is_dir():
            raise RuntimeError("Recording session not found")
        if self.recording_session_dir is not None and self.recording_session_dir.name == safe_name and self.recording_active:
            raise RuntimeError("Cannot upload an active recording session")

        upload_urls = self._build_cloud_upload_urls()
        zip_path = self._create_session_zip(session_dir)
        capture_date = self._capture_date_from_session(safe_name)

        response = None
        used_url = ""
        last_error = ""
        for upload_url in upload_urls:
            with open(zip_path, "rb") as f:
                file_field = "FileStream" if upload_url.lower().endswith("/api/video/uploadzipfile") else "VideoStream"
                files = {
                    file_field: (zip_path.name, f, "application/x-zip-compressed"),
                }
                data = {
                    "Ext": "zip",
                    "CaptureDate": capture_date,
                }
                response = requests.post(upload_url, files=files, data=data, timeout=180)

            if response.status_code == 200:
                used_url = upload_url
                break
            last_error = f"{upload_url} -> {response.status_code}: {response.text[:200]}"

        if response is None or response.status_code != 200:
            raise RuntimeError(f"Cloud upload failed: {last_error or 'No response from cloud API'}")

        self._log(f"[APP] Cloud upload success: {safe_name} -> {used_url}")
        cloud_link = (response.text or "").strip()
        if cloud_link:
            url_file = self._persist_cloud_url(session_dir, cloud_link)
            self._log(f"[APP] Cloud file URL: {cloud_link}")
            self._log(f"[APP] Saved cloud URL: {url_file}")
            print(f"[APP] Cloud file URL: {cloud_link}")
        return {
            "session": safe_name,
            "zip": zip_path.name,
            "status_code": response.status_code,
            "upload_url": used_url,
            "cloud_file_url": cloud_link,
            "cloud_url_file": str((session_dir / "cloud_upload_url.txt")) if cloud_link else None,
            "response": response.text,
        }

    def upload_all_sessions_to_cloud(self) -> Dict[str, Any]:
        sessions = [p for p in self.resolve_recordings_dir().iterdir() if p.is_dir()]
        sessions.sort(key=lambda p: p.stat().st_mtime)
        results: List[Dict[str, Any]] = []
        for session in sessions:
            try:
                result = self.upload_session_to_cloud(session.name)
                results.append({"session": session.name, "ok": True, "detail": result})
            except Exception as exc:
                results.append({"session": session.name, "ok": False, "error": str(exc)})
        ok_count = sum(1 for r in results if r["ok"])
        return {
            "total": len(results),
            "uploaded": ok_count,
            "failed": len(results) - ok_count,
            "results": results,
        }

    def _build_session_dir(self, filename: Optional[str] = None) -> Path:
        out_dir = self.resolve_recordings_dir()
        if filename:
            safe = self._sanitize_filename(filename)
            stem = Path(safe).stem
            session_name = stem
        else:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            session_name = f"humdetector_{ts}"
        session_dir = out_dir / session_name
        session_dir.mkdir(parents=True, exist_ok=True)
        return session_dir

    def _depth_to_points_dense(self, depth_frame: Optional[np.ndarray]) -> Optional[np.ndarray]:
        if depth_frame is None or depth_frame.size == 0:
            return None

        valid = (depth_frame > 0) & (depth_frame < 20000)
        if not np.any(valid):
            return None

        ys, xs = np.where(valid)
        z = depth_frame[ys, xs].astype(np.float32) / 1000.0

        h, w = depth_frame.shape[:2]
        fx = max(1.0, 0.85 * float(w))
        fy = max(1.0, 0.85 * float(h))
        cx = float(w) * 0.5
        cy = float(h) * 0.5

        x = ((xs.astype(np.float32) - cx) / fx) * z
        y = ((ys.astype(np.float32) - cy) / fy) * z
        points = np.stack([x, -y, z], axis=1)
        return points

    def _init_rrd_recording(self, session_name: str, session_dir: Path) -> None:
        if rr is None:
            self.recording_rrd_ready = False
            self._log("[ERR] rerun-sdk is not available, .rrd will not be written")
            return
        try:
            rr.init(f"tebs_humdetector_{session_name}", spawn=False)
            self.recording_rrd_path = session_dir / "depth.rrd"
            rr.save(str(self.recording_rrd_path))
            rr.set_time_seconds("time", time.time())
            rr.log("metrics/recording_start", rr.TextLog(f"session={session_name}"))
            self.recording_rrd_ready = True
        except Exception as exc:
            self.recording_rrd_ready = False
            self._log(f"[ERR] Failed to initialize .rrd logging: {exc}")

    def _log_rrd_frame(
        self,
        frame_index: int,
        frame_time_s: float,
        rgb_frame: np.ndarray,
        depth_frame_raw: Optional[np.ndarray],
        person_count: int,
        nearest_person_m: Optional[float],
    ) -> None:
        if not self.recording_rrd_ready or rr is None:
            return

        points = self._depth_to_points_dense(depth_frame_raw)
        if points is None or points.size == 0:
            return

        min_m, med_m, max_m = self._depth_stats_from_frame(depth_frame_raw)
        nearest_text = f"{nearest_person_m:.3f}" if nearest_person_m is not None else "n/a"
        stats_text = (
            f"frame={frame_index} persons={person_count} nearest_m={nearest_text} "
            f"depth_min_m={min_m if min_m is not None else 'n/a'} "
            f"depth_med_m={med_m if med_m is not None else 'n/a'} "
            f"depth_max_m={max_m if max_m is not None else 'n/a'}"
        )

        rr.set_time_seconds("time", frame_time_s)
        rr.set_time_sequence("frame", frame_index)
        rr.log("camera/rgb", rr.Image(cv2.cvtColor(rgb_frame, cv2.COLOR_BGR2RGB)))
        rr.log("world/depth_points", rr.Points3D(points))
        rr.log("metrics/status", rr.TextLog(stats_text))

    def _finalize_rrd_recording(self, rrd_path: Optional[Path]) -> None:
        if not self.recording_rrd_ready or rr is None or rrd_path is None:
            return
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        try:
            rr.set_time_seconds("time", time.time())
            rr.log("metrics/recording_end", rr.TextLog(f"session_closed_at={ts}"))
            rr.disconnect()
            self._log(f"[APP] RRD saved: {rrd_path}")
        except Exception as exc:
            self._log(f"[ERR] Failed to save .rrd file: {exc}")
        finally:
            self.recording_rrd_ready = False

    def _open_writer(self, base_path: Path, frame_size: Tuple[int, int]) -> Tuple[cv2.VideoWriter, Path]:
        codecs = [
            ("mp4v", ".mp4"),
            ("avc1", ".mp4"),
            ("XVID", ".avi"),
            ("MJPG", ".avi"),
        ]
        for code, ext in codecs:
            candidate = base_path.with_suffix(ext)
            fourcc = cv2.VideoWriter_fourcc(*code)
            writer = cv2.VideoWriter(str(candidate), fourcc, self.recording_fps, frame_size)
            if writer.isOpened():
                self._log(f"[APP] Recording codec active: {code} -> {candidate.name}")
                return writer, candidate
            writer.release()
        raise RuntimeError("Unable to initialize video writer")

    def _decode_latest_rgb_frame(self) -> Optional[np.ndarray]:
        with self.frame_lock:
            rgb_bytes = self.rgb_jpeg
        if rgb_bytes is None:
            return None
        arr = np.frombuffer(rgb_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return frame

    def _wait_for_rgb_frame(self, timeout_s: float = 3.0) -> bool:
        deadline = time.time() + max(0.1, timeout_s)
        while time.time() < deadline:
            with self.frame_lock:
                ready = self.rgb_jpeg is not None
            if ready:
                return True
            if not self.running:
                break
            time.sleep(0.03)
        return False

    def _ensure_rgb_writer_from_latest_frame(self) -> None:
        if self.recording_session_dir is None or self.recording_writer is not None:
            return
        frame = self._decode_latest_rgb_frame()
        if frame is None:
            return
        h, w = frame.shape[:2]
        base_path = self.recording_session_dir / "rgb"
        writer, final_path = self._open_writer(base_path, (w, h))
        self.recording_writer = writer
        self.recording_rgb_path = final_path
        self.recording_state = "active"
        # Seed one frame so very short sessions still include an RGB file.
        self.recording_writer.write(frame)
        self._log(f"[APP] Recording started: {self.recording_session_dir} | rgb={final_path.name} | rrd=depth.rrd")

    def start_recording(self, filename: Optional[str] = None) -> str:
        if not self.running:
            raise RuntimeError("Monitor must be running before recording")
        if not self._wait_for_rgb_frame(timeout_s=3.0):
            raise RuntimeError("Monitor is not ready yet. Wait for RGB live feed, then start recording.")
        with self.recording_lock:
            if self.recording_active:
                raise RuntimeError("Recording is already active")
            session_dir = self._build_session_dir(filename)
            self.recording_active = True
            self.recording_state = "pending"
            self.recording_writer = None
            self.recording_session_dir = session_dir
            self.recording_rgb_path = None
            self.recording_rrd_path = None
            self.recording_path = session_dir
            self._init_rrd_recording(session_dir.name, session_dir)
            try:
                self._ensure_rgb_writer_from_latest_frame()
            except Exception as exc:
                self._log(f"[ERR] RGB writer bootstrap failed: {exc}")
            self._log("[APP] Recording start requested")
            return str(session_dir)

    def stop_recording(self) -> Optional[str]:
        with self.recording_lock:
            if not self.recording_active and self.recording_writer is None:
                return None
            self.recording_active = False
            self.recording_state = "idle"
            writer = self.recording_writer
            session_dir = self.recording_session_dir
            rgb_path = self.recording_rgb_path
            rrd_path = self.recording_rrd_path
            self.recording_writer = None
            self.recording_session_dir = None
            self.recording_rgb_path = None
            self.recording_rrd_path = None
            self.recording_path = None
        if writer is not None:
            writer.release()
        self._finalize_rrd_recording(rrd_path)
        if session_dir is not None:
            rgb_name = rgb_path.name if rgb_path is not None else "rgb(n/a)"
            rrd_name = rrd_path.name if rrd_path is not None else "depth.rrd(n/a)"
            self._log(f"[APP] Recording stopped: {session_dir} | files: {rgb_name}, {rrd_name}")
            return str(session_dir)
        self._log("[APP] Recording stopped")
        return None

    def _depth_stats_from_frame(self, depth_frame: Optional[np.ndarray]) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        if depth_frame is None or depth_frame.size == 0:
            return None, None, None
        valid = depth_frame[(depth_frame > 0) & (depth_frame < 20000)]
        if valid.size == 0:
            return None, None, None
        return (
            float(np.min(valid) / 1000.0),
            float(np.median(valid) / 1000.0),
            float(np.max(valid) / 1000.0),
        )

    def write_recording_frame(
        self,
        frame_index: int,
        frame_time_s: float,
        rgb_frame: np.ndarray,
        depth_frame_raw: Optional[np.ndarray],
        person_count: int,
        nearest_person_m: Optional[float],
    ) -> None:
        if not self.recording_active:
            return
        h, w = rgb_frame.shape[:2]

        with self.recording_lock:
            if not self.recording_active:
                return
            if self.recording_writer is None:
                base_dir = self.recording_session_dir or self._build_session_dir(None)
                base_path = base_dir / "rgb"
                writer, final_path = self._open_writer(base_path, (w, h))
                self.recording_writer = writer
                self.recording_rgb_path = final_path
                self.recording_path = self.recording_session_dir or base_dir
                self.recording_state = "active"
                self._log(f"[APP] Recording started: {base_dir} | rgb={final_path.name} | rrd=depth.rrd")
            assert self.recording_writer is not None
            self.recording_writer.write(rgb_frame)

            try:
                self._log_rrd_frame(
                    frame_index,
                    frame_time_s,
                    rgb_frame,
                    depth_frame_raw,
                    person_count,
                    nearest_person_m,
                )
            except Exception as exc:
                self.recording_state = "error"
                self._log(f"[ERR] .rrd frame logging failed: {exc}")
                self.recording_rrd_ready = False

    def list_recordings(self) -> Dict[str, Any]:
        out_dir = self.resolve_recordings_dir()
        sessions = [p for p in out_dir.iterdir() if p.is_dir()]
        sessions.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        active_name = self.recording_session_dir.name if self.recording_session_dir is not None else None
        entries: List[Dict[str, Any]] = []
        for session in sessions:
            child_files = [f for f in session.iterdir() if f.is_file()]
            total_size = sum(f.stat().st_size for f in child_files)
            rgb_file = next((f.name for f in child_files if f.name.lower().startswith("rgb.")), None)
            rrd_file = next((f.name for f in child_files if f.suffix.lower() == ".rrd"), None)
            cloud_url_file = session / "cloud_upload_url.txt"
            cloud_file_url = None
            if cloud_url_file.exists():
                try:
                    cloud_file_url = cloud_url_file.read_text(encoding="utf-8").strip() or None
                except Exception:
                    cloud_file_url = None
            entries.append(
                {
                    "name": session.name,
                    "size_mb": round(total_size / (1024 * 1024), 3),
                    "modified_ts": session.stat().st_mtime,
                    "active": session.name == active_name,
                    "files": {
                        "rgb": rgb_file,
                        "rrd": rrd_file,
                        "zip": (session.with_suffix(".zip").name if session.with_suffix(".zip").exists() else None),
                        "cloud_url": cloud_file_url,
                        "cloud_url_file": (cloud_url_file.name if cloud_url_file.exists() else None),
                    },
                }
            )
        return {
            "directory": str(out_dir),
            "recordings": entries,
            "count": len(entries),
        }

    def delete_recording(self, filename: str) -> str:
        safe_name = self._sanitize_filename(filename)
        with self.recording_lock:
            if self.recording_session_dir is not None and self.recording_session_dir.name == safe_name and self.recording_active:
                raise RuntimeError("Cannot delete an active recording")
        target = self.resolve_recordings_dir() / safe_name
        if not target.exists() or not target.is_dir():
            raise RuntimeError("Recording session not found")
        try:
            shutil.rmtree(target)
        except PermissionError as exc:
            raise RuntimeError("Recording session is currently in use") from exc
        self._log(f"[APP] Recording deleted: {target.name}")
        return target.name

    def _update_status(self, state: str, message: str, persons: int = 0, nearest: Optional[float] = None) -> None:
        self.last_status = {
            "scan": "ON" if self.scan_enabled else "OFF",
            "persons": persons,
            "nearest": nearest,
            "state": state,
            "message": message,
            "ts": time.time(),
        }

    def _set_frames(self, rgb_frame: np.ndarray, depth_frame_vis: np.ndarray) -> None:
        now_ts = time.time()
        try:
            ok_rgb, rgb_enc = cv2.imencode(".jpg", rgb_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        except Exception:
            ok_rgb = False
            rgb_enc = None
        try:
            ok_depth, depth_enc = cv2.imencode(".jpg", depth_frame_vis, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        except Exception:
            ok_depth = False
            depth_enc = None
        with self.frame_lock:
            if ok_rgb and rgb_enc is not None:
                self.rgb_jpeg = rgb_enc.tobytes()
                self.rgb_frame_ts = now_ts
            if ok_depth and depth_enc is not None:
                self.depth_jpeg = depth_enc.tobytes()
                self.depth_frame_ts = now_ts

    def _frame_is_fresh(self, frame_ts: Optional[float], stale_after_s: float = 1.0) -> bool:
        if frame_ts is None:
            return False
        return (time.time() - frame_ts) <= max(0.1, stale_after_s)

    def frame_age_ms(self, frame_type: str) -> Optional[int]:
        with self.frame_lock:
            frame_ts = self.rgb_frame_ts if frame_type == "rgb" else self.depth_frame_ts
        if frame_ts is None:
            return None
        return int(max(0.0, (time.time() - frame_ts) * 1000.0))

    def stream_health(self) -> Dict[str, Any]:
        rgb_age = self.frame_age_ms("rgb")
        depth_age = self.frame_age_ms("depth")
        return {
            "rgb_age_ms": rgb_age,
            "depth_age_ms": depth_age,
            "rgb_fresh": rgb_age is not None and rgb_age <= 1000,
            "depth_fresh": depth_age is not None and depth_age <= 1000,
        }

    def get_frame(self, frame_type: str) -> Optional[bytes]:
        with self.frame_lock:
            if frame_type == "rgb":
                return self.rgb_jpeg
            return self.depth_jpeg

    def get_frame_b64(self, frame_type: str) -> Optional[str]:
        """Return the latest JPEG frame as a base64-encoded string."""
        raw = self.get_frame(frame_type)
        if raw is None:
            return None
        return base64.b64encode(raw).decode("ascii")

    def _sample_depth_points(self, depth_frame: Optional[np.ndarray], max_points: int = 1200) -> None:
        if depth_frame is None or depth_frame.size == 0:
            self.depth_points = []
            self.depth_summary = {
                "valid_count": 0,
                "min_m": None,
                "median_m": None,
                "max_m": None,
            }
            return

        h, w = depth_frame.shape
        valid_mm_all = depth_frame[depth_frame > 0]
        if valid_mm_all.size > 0:
            self.depth_summary = {
                "valid_count": int(valid_mm_all.size),
                "min_m": float(np.min(valid_mm_all) / 1000.0),
                "median_m": float(np.median(valid_mm_all) / 1000.0),
                "max_m": float(np.max(valid_mm_all) / 1000.0),
            }
        else:
            self.depth_summary = {
                "valid_count": 0,
                "min_m": None,
                "median_m": None,
                "max_m": None,
            }

        step = max(1, int(np.sqrt((h * w) / max_points)))
        sampled = depth_frame[::step, ::step]

        points: List[List[float]] = []
        for y in range(sampled.shape[0]):
            for x in range(sampled.shape[1]):
                mm = int(sampled[y, x])
                if mm <= 0:
                    continue
                z = mm / 1000.0
                nx = (x * step / max(1, w - 1)) * 2.0 - 1.0
                ny = (y * step / max(1, h - 1)) * 2.0 - 1.0
                points.append([nx, -ny, z])

        self.depth_points = points[:max_points]

    def _run(self) -> None:
        alert_bgm: Optional[AlertBgmController] = None
        self.running = True
        self.starting = True
        self.startup_error = None
        self._update_status("starting", "Starting monitor")
        self._log("[APP] Starting TEBS HUMDETECTOR monitor...")
        
        # Print platform info for debugging
        print_platform_info()

        # Use platform-specific restart limits
        max_restart_cycles = PLATFORM_CONFIG.max_restart_attempts
        restart_count = 0

        try:
            engine = init_tts(not self.config.audio_enabled)
            audio_enabled = self.config.audio_enabled
            if audio_enabled and engine is None:
                self._log("[WARN] Voice engine unavailable. Continuing with BGM/beep alerts.")
            bgm_path = resolve_alert_bgm_path()
            if audio_enabled and bgm_path is None:
                self._log("[WARN] BGM file not found. Put .wav/.mp3/.mpeg/.ogg/.m4a in Alert BGM folder.")
                bgm_path = ALERT_BGM_PATH
            elif audio_enabled and bgm_path is not None:
                self._log(f"[OUT] BGM source: {bgm_path}")
            alert_bgm = AlertBgmController(bgm_path or ALERT_BGM_PATH)
            nearest_filter = StableDistanceFilter(history_size=5, hold_frames=2, max_jump_up_m=1.5, outlier_accept_count=4)
            use_depth_pipeline = PLATFORM_CONFIG.enable_depth_pipeline
            use_grayscale = PLATFORM_CONFIG.use_grayscale_rgb

            while not self.stop_event.is_set():
                pipeline = None
                device = None
                q_rgb = None
                q_det = None
                q_depth = None

                started = False
                startup_err = "Unknown startup error"
                for startup_attempt in range(1, 4):
                    try:
                        pipeline = dai.Pipeline()
                        graph_info = build_graph(pipeline, self.config.confidence, enable_depth=use_depth_pipeline)
                        depth_enabled = bool(graph_info.get("depth_enabled", use_depth_pipeline))
                        self._log(
                            "[APP] OAK-D profile: "
                            f"platform={'Pi' if PLATFORM_CONFIG.is_raspberry_pi else 'Desktop'}, "
                            f"usb={'USB2(forced)' if PLATFORM_CONFIG.force_usb2 else 'USB3(auto)'}, "
                            f"rgb_fps={OAKD_SAFE_RGB_FPS}, "
                            f"nn_shaves={OAKD_SAFE_NN_SHAVES}, "
                            f"nn_threads={OAKD_SAFE_NN_THREADS}, "
                            f"lr_check={'ON' if OAKD_SAFE_LR_CHECK else 'OFF'}, "
                            f"subpixel={'ON' if PLATFORM_CONFIG.enable_subpixel else 'OFF'}, "
                            f"extended_disp={'ON' if PLATFORM_CONFIG.enable_extended_disparity else 'OFF'}, "
                            f"median_filter={PLATFORM_CONFIG.median_filter_mode}, "
                            f"mode={'RGB+NN+DEPTH' if depth_enabled else 'RGB+NN'}"
                        )
                        try:
                            # Platform-specific USB speed handling
                            if PLATFORM_CONFIG.force_usb2:
                                # Force USB2 on Raspberry Pi to avoid power brownouts
                                device = dai.Device(pipeline, maxUsbSpeed=dai.UsbSpeed.HIGH)
                                self._log("[PLATFORM] Using USB2 mode (forced for Pi stability)")
                            else:
                                # Allow USB3 negotiation on Windows/Desktop
                                try:
                                    device = dai.Device(pipeline)
                                except RuntimeError:
                                    # Fallback to USB2 if USB3 fails
                                    device = dai.Device(pipeline, maxUsbSpeed=dai.UsbSpeed.HIGH)
                                    self._log("[PLATFORM] Fallback to USB2 mode")
                        except RuntimeError:
                            # Final fallback
                            device = dai.Device(pipeline, maxUsbSpeed=dai.UsbSpeed.HIGH)
                        q_rgb = device.getOutputQueue("rgb", maxSize=2, blocking=False)
                        q_det = device.getOutputQueue("det", maxSize=2, blocking=False)
                        q_depth = device.getOutputQueue("depth", maxSize=2, blocking=False) if depth_enabled else None
                        started = True
                        self.startup_error = None
                        break
                    except Exception as exc:
                        startup_err = str(exc)
                        self._log(f"[ERR] Startup attempt {startup_attempt} failed: {exc}")
                        log_error(
                            exc,
                            context=f"OAK-D device startup attempt {startup_attempt}/3",
                            additional_info={
                                "platform": "Pi" if PLATFORM_CONFIG.is_raspberry_pi else "Desktop",
                                "usb_mode": "USB2" if PLATFORM_CONFIG.force_usb2 else "USB3",
                                "rgb_fps": OAKD_SAFE_RGB_FPS,
                                "depth_enabled": use_depth_pipeline,
                                "attempt": startup_attempt,
                            }
                        )
                        if startup_attempt < 3 and not self.stop_event.is_set():
                            time.sleep(1.0)

                if not started:
                    if use_depth_pipeline:
                        use_depth_pipeline = False
                        self._log("[WARN] Depth pipeline startup failed. Retrying in RGB+NN fallback mode.")
                        time.sleep(1.0)
                        continue
                    self.starting = False
                    self.startup_error = startup_err
                    self._update_status("error", "Camera startup failed")
                    self._log(f"[ERR] Startup failed after retries: {startup_err}")
                    break

                self._log("[OUT] Pipeline started. Waiting for camera frames...")
                self._update_status("running", "Monitor running")

                last_alert_time = 0.0
                last_log_time = 0.0
                was_in_danger = False
                stream_failed = False
                frame_index = 0
                
                # Tracking states for visualization between async NN inferences
                last_detections = []
                nearest_person_m = None
                person_count = 0

                try:
                    while not self.stop_event.is_set():
                        in_rgb = self._latest_packet(q_rgb) if q_rgb is not None else None
                        if in_rgb is None:
                            time.sleep(0.01)
                            continue

                        frame = in_rgb.getCvFrame()
                        
                        # Convert to grayscale if low-bandwidth mode is enabled
                        if use_grayscale and len(frame.shape) == 3:
                            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                            frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)  # Convert back to 3-channel for display
                        
                        h, w = frame.shape[:2]

                        if self.starting and self.first_frame_ts is None:
                            self.first_frame_ts = time.time()
                            self.starting = False
                            mode_info = []
                            if not use_depth_pipeline:
                                mode_info.append("depth disabled")
                            if use_grayscale:
                                mode_info.append("grayscale mode")
                            mode_str = f" ({', '.join(mode_info)})" if mode_info else ""
                            self._log(f"[APP] First frame received. Monitor is live{mode_str}.")

                        in_depth = self._latest_packet(q_depth) if q_depth is not None else None
                        depth_frame = in_depth.getFrame() if in_depth is not None else None
                        depth_vis = (
                            to_depth_vis(depth_frame, self.config.max_depth)
                            if depth_frame is not None
                            else cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
                        )

                        in_det = self._latest_packet(q_det) if q_det is not None else None
                        
                        # Only update spatial tracking and alerts if we have a fresh NN detection packet
                        if in_det is not None:
                            raw_detections = in_det.detections
                            person_count = 0
                            nearest_person_m_raw: Optional[float] = None
                            
                            # Build a safe list to retain for drawing between NN inferences
                            new_last_detections = []

                            if self.scan_enabled:
                                for det in raw_detections:
                                    if det.label != PERSON_LABEL_ID:
                                        continue

                                    distance_m = estimate_distance_m(depth_frame, det)
                                    if distance_m is None:
                                        distance_m = estimate_distance_from_bbox(det, h)
                                    if distance_m is None:
                                        continue
                                    
                                    new_last_detections.append({
                                        'xmin': det.xmin,
                                        'ymin': det.ymin,
                                        'xmax': det.xmax,
                                        'ymax': det.ymax,
                                        'distance': distance_m
                                    })

                                    person_count += 1
                                    if nearest_person_m_raw is None or distance_m < nearest_person_m_raw:
                                        nearest_person_m_raw = distance_m

                            last_detections = new_last_detections

                            # Notice how we only update the filter and trigger rules when in_det is valid
                            nearest_person_m = nearest_filter.update(nearest_person_m_raw)

                            in_danger = (
                                self.scan_enabled
                                and audio_enabled
                                and nearest_person_m is not None
                                and nearest_person_m <= self.config.alert_distance
                            )
                            if in_danger:
                                if (not was_in_danger) and (time.time() - last_alert_time) >= self.config.cooldown:
                                    if engine is not None:
                                        speak_alert(engine, "Do not move the truck. Person detected nearby.")
                                    elif winsound is not None:
                                        try:
                                            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                                        except Exception as exc:  # pragma: no cover
                                            self._log(f"[WARN] Windows beep failed: {exc}")
                                    last_alert_time = time.time()
                                if alert_bgm is not None:
                                    alert_bgm.start()
                            else:
                                if alert_bgm is not None:
                                    alert_bgm.stop()
                            was_in_danger = in_danger

                            if not self.scan_enabled:
                                nearest_filter.reset()
                        else:
                            # In-between NN frames (which run at lower FPS than RGB camera frames):
                            # Retain the last known state!
                            pass

                        # Render persistent boxes
                        if self.scan_enabled and last_detections:
                            for det_info in last_detections:
                                x1 = max(0, min(w - 1, int(det_info['xmin'] * w)))
                                y1 = max(0, min(h - 1, int(det_info['ymin'] * h)))
                                x2 = max(0, min(w - 1, int(det_info['xmax'] * w)))
                                y2 = max(0, min(h - 1, int(det_info['ymax'] * h)))
                                distance_m = det_info['distance']

                                color = color_for_distance(distance_m, self.config.alert_distance)
                                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                                cv2.putText(
                                    frame,
                                    f"person {distance_m:.2f}m",
                                    (x1, max(20, y1 - 8)),
                                    cv2.FONT_HERSHEY_SIMPLEX,
                                    0.52,
                                    color,
                                    2,
                                )

                        cv2.putText(frame, "RGB LIVE", (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (240, 240, 240), 2)
                        cv2.putText(depth_vis, "DEPTH LIVE", (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)

                        self._set_frames(frame, depth_vis)
                        try:
                            self.write_recording_frame(
                                frame_index,
                                time.time(),
                                frame,
                                depth_frame,
                                person_count,
                                nearest_person_m,
                            )
                        except Exception as exc:
                            self._log(f"[ERR] Recording failed: {exc}")
                            self.recording_state = "error"
                            self.stop_recording()
                        frame_index += 1
                        self._sample_depth_points(depth_frame)
                        self._update_status("running", "Monitor running", person_count, nearest_person_m)

                        if time.time() - last_log_time >= 1.0:
                            nearest_text = f"{nearest_person_m:.2f}m" if nearest_person_m is not None else "n/a"
                            self._log(
                                f"[OUT] Scan={'ON' if self.scan_enabled else 'OFF'} | Persons={person_count} | Nearest={nearest_text}"
                            )
                            last_log_time = time.time()

                except RuntimeError as exc:
                    stream_failed = True
                    self._log(f"[ERR] Runtime communication issue: {exc}")
                    log_error(
                        exc,
                        context="OAK-D runtime communication failure",
                        additional_info={
                            "platform": "Pi" if PLATFORM_CONFIG.is_raspberry_pi else "Desktop",
                            "restart_count": restart_count,
                            "max_restarts": max_restart_cycles,
                        }
                    )
                    self._update_status("recovering", "Recovering camera link")
                except Exception as exc:
                    stream_failed = True
                    self._log(f"[ERR] Runtime failure: {exc}")
                    log_error(
                        exc,
                        context="OAK-D runtime unexpected failure",
                        additional_info={
                            "platform": "Pi" if PLATFORM_CONFIG.is_raspberry_pi else "Desktop",
                            "restart_count": restart_count,
                            "max_restarts": max_restart_cycles,
                        }
                    )
                    self._update_status("recovering", "Recovering runtime")
                finally:
                    if alert_bgm is not None:
                        alert_bgm.stop()
                    if device is not None:
                        try:
                            device.close()
                        except Exception:
                            pass

                if self.stop_event.is_set():
                    break

                if stream_failed:
                    # Retry with the exact same pipeline settings instead of falling back to RGB+NN
                    restart_count += 1
                    if restart_count > max_restart_cycles:
                        self.startup_error = "Runtime restart limit reached"
                        self._update_status("error", "Camera runtime failed")
                        self._log("[ERR] Runtime restart limit reached. Stop/start monitor to retry.")
                        break
                    # Use platform-specific cooldown
                    cooldown_s = min(10.0, PLATFORM_CONFIG.restart_cooldown_base + (restart_count * 0.5))
                    self._log(f"[APP] Restarting monitor pipeline ({restart_count}/{max_restart_cycles}) in {cooldown_s:.1f}s...")
                    time.sleep(cooldown_s)

        except Exception as exc:
            self.startup_error = str(exc)
            self._update_status("error", "Monitor crashed")
            self._log(f"[ERR] Unhandled monitor failure: {exc}")
            log_error(
                exc,
                context="Unhandled monitor failure in main loop",
                additional_info={
                    "platform": "Pi" if PLATFORM_CONFIG.is_raspberry_pi else "Desktop",
                    "config": asdict(self.config),
                }
            )
        finally:
            self.running = False
            self.starting = False
            self.stop_recording()
            if alert_bgm is not None:
                alert_bgm.close()
            with self.frame_lock:
                self.rgb_jpeg = None
                self.depth_jpeg = None
                self.rgb_frame_ts = None
                self.depth_frame_ts = None
            if self.last_status.get("state") not in ("error",):
                self._update_status("stopped", "Monitor stopped")
            self._log("[APP] Monitor stopped")


app = FastAPI(title="TEBS HUMDETECTOR API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
runtime = AppRuntime()


@app.get("/api/system/logs/summary")
def get_error_summary() -> Dict[str, Any]:
    """Get summary of all errors in current session."""
    try:
        logger = runtime.error_logger
        error_files = sorted(logger.log_dir.glob(f"error_{logger.session_id}_*.txt"))
        
        errors = []
        for error_file in error_files:
            try:
                with open(error_file, "r", encoding="utf-8") as f:
                    content = f.read()
                errors.append({
                    "filename": error_file.name,
                    "path": str(error_file),
                    "size": error_file.stat().st_size,
                    "modified": error_file.stat().st_mtime,
                })
            except Exception:
                pass
        
        return {
            "ok": True,
            "session_id": logger.session_id,
            "error_count": logger.error_count,
            "log_directory": str(logger.log_dir),
            "errors": errors,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/system/logs/{filename}")
def get_error_log(filename: str) -> Dict[str, Any]:
    """Get content of a specific error log file."""
    try:
        logger = runtime.error_logger
        
        # Sanitize filename
        if ".." in filename or "/" in filename or "\\" in filename:
            raise HTTPException(status_code=400, detail="Invalid filename")
        
        error_file = logger.log_dir / filename
        if not error_file.exists():
            raise HTTPException(status_code=404, detail="Error log not found")
        
        with open(error_file, "r", encoding="utf-8") as f:
            content = f.read()
        
        return {
            "ok": True,
            "filename": filename,
            "content": content,
            "size": error_file.stat().st_size,
            "modified": error_file.stat().st_mtime,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"ok": "true"}


@app.get("/api/status")
def status() -> Dict[str, Any]:
    recording_file = runtime.recording_rgb_path.name if runtime.recording_rgb_path is not None else None
    recording_session = runtime.recording_session_dir.name if runtime.recording_session_dir is not None else None
    recording_rrd = runtime.recording_rrd_path.name if runtime.recording_rrd_path is not None else None
    stream_health = runtime.stream_health()
    return {
        "runtime": runtime.last_status,
        "config": asdict(runtime.config),
        "running": runtime.running,
        "starting": runtime.starting,
        "startup_error": runtime.startup_error,
        "compatibility_error": runtime.compatibility_error,
        "first_frame_ts": runtime.first_frame_ts,
        "stream_health": stream_health,
        "recording": {
            "active": runtime.recording_active,
            "file": recording_file,
            "session": recording_session,
            "rrd": recording_rrd,
            "state": runtime.recording_state,
        },
    }


@app.get("/api/stream/health")
def stream_health() -> Dict[str, Any]:
    return {
        "ok": True,
        "running": runtime.running,
        "starting": runtime.starting,
        "startup_error": runtime.startup_error,
        "stream_health": runtime.stream_health(),
    }


@app.post("/api/config")
def update_config(payload: ConfigPayload) -> Dict[str, Any]:
    was_running = runtime.running
    runtime.set_config(payload)
    return {
        "ok": True,
        "running": was_running,
        "note": "Configuration saved. Restart monitor for confidence changes to take effect.",
        "config": asdict(runtime.config),
    }


@app.post("/api/monitor/start")
def start_monitor() -> Dict[str, Any]:
    started = runtime.start()
    if not started:
        return {
            "ok": False,
            "message": "Monitor start blocked",
            "running": runtime.running,
            "starting": runtime.starting,
            "startup_error": runtime.startup_error,
            "compatibility_error": runtime.compatibility_error,
            "requested_at": runtime.last_start_request_ts,
        }
    return {
        "ok": True,
        "message": "Monitor start requested",
        "running": runtime.running,
        "starting": runtime.starting,
        "startup_error": runtime.startup_error,
        "compatibility_error": runtime.compatibility_error,
        "requested_at": runtime.last_start_request_ts,
    }


@app.post("/api/monitor/stop")
def stop_monitor() -> Dict[str, Any]:
    runtime.stop()
    return {"ok": True, "message": "Monitor stop requested"}


@app.post("/api/monitor/toggle-scan")
def toggle_scan() -> Dict[str, Any]:
    scan_enabled = runtime.toggle_scan()
    return {"ok": True, "scan_enabled": scan_enabled}


@app.post("/api/device/check")
def check_device() -> Dict[str, Any]:
    try:
        devices = dai.Device.getAllAvailableDevices()
        return {
            "ok": True,
            "depthai_version": dai.__version__,
            "count": len(devices),
            "devices": [str(d) for d in devices],
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/camera/test")
def run_camera_test() -> Dict[str, Any]:
    if runtime.running:
        raise HTTPException(status_code=409, detail="Stop monitor before running camera test")
    try:
        subprocess.Popen(
            [sys.executable, "-m", "depthai_cli.cam_test", "-show"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        runtime._log("[APP] Camera test launched")
        return {"ok": True, "message": "Camera test launched"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/recording/start")
def start_recording(payload: Optional[RecordingStartPayload] = None) -> Dict[str, Any]:
    try:
        path = runtime.start_recording(payload.filename if payload is not None else None)
        return {
            "ok": True,
            "message": "Recording start requested",
            "session_dir": path,
            "files": {
                "rgb": "rgb.mp4 (or codec fallback extension)",
                "rrd": "depth.rrd",
            },
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/recording/stop")
def stop_recording() -> Dict[str, Any]:
    try:
        path = runtime.stop_recording()
        return {
            "ok": True,
            "message": "Recording stopped",
            "session_dir": path,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/recordings/list")
def list_recordings() -> Dict[str, Any]:
    try:
        payload = runtime.list_recordings()
        return {"ok": True, **payload}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.delete("/api/recordings/{filename}")
def delete_recording(filename: str) -> Dict[str, Any]:
    try:
        deleted = runtime.delete_recording(filename)
        return {"ok": True, "deleted": deleted}
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/cloud/upload/{session_name}")
def upload_session_cloud(session_name: str) -> Dict[str, Any]:
    try:
        result = runtime.upload_session_to_cloud(session_name)
        return {"ok": True, **result}
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/cloud/upload-all")
def upload_all_cloud() -> Dict[str, Any]:
    try:
        result = runtime.upload_all_sessions_to_cloud()
        return {"ok": True, **result}
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


def _mjpeg_stream(frame_type: str):
    boundary = b"--frame"
    no_frame_since: Optional[float] = None
    last_yielded: Optional[bytes] = None
    min_interval = 1.0 / 15.0  # Cap at ~15 fps to avoid flooding the browser
    last_yield_time = 0.0
    while True:
        frame = runtime.get_frame(frame_type)
        if frame is None:
            if runtime.stop_event.is_set():
                break
            if not runtime.running and not runtime.starting:
                break
            if no_frame_since is None:
                no_frame_since = time.time()
            elif (time.time() - no_frame_since) > 5.0:
                break
            time.sleep(0.05)
            continue
        no_frame_since = None
        age_ms = runtime.frame_age_ms(frame_type)
        if age_ms is not None and age_ms > 4000:
            # Frame is very stale – camera likely stopped producing new data.
            time.sleep(0.1)
            continue
        # Throttle: skip if we already sent this exact frame recently
        now = time.time()
        if frame is last_yielded and (now - last_yield_time) < min_interval:
            time.sleep(0.02)
            continue
        # Rate-limit output to avoid overwhelming the browser
        elapsed = now - last_yield_time
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)
        yield boundary + b"\r\n"
        yield b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
        last_yielded = frame
        last_yield_time = time.time()


@app.get("/stream/rgb.mjpg")
def stream_rgb() -> StreamingResponse:
    return StreamingResponse(
        _mjpeg_stream("rgb"),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/stream/depth.mjpg")
def stream_depth() -> StreamingResponse:
    return StreamingResponse(
        _mjpeg_stream("depth"),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.websocket("/ws/events")
async def ws_events(ws: WebSocket) -> None:
    await ws.accept()
    try:
        while True:
            logs: List[str] = []
            while not runtime.log_queue.empty() and len(logs) < 100:
                logs.append(runtime.log_queue.get_nowait())

            # Include frame data as base64 so the UI can render them
            # without relying on separate MJPEG HTTP streams.
            rgb_b64 = runtime.get_frame_b64("rgb")
            depth_b64 = runtime.get_frame_b64("depth")

            payload = {
                "type": "tick",
                "status": runtime.last_status,
                "running": runtime.running,
                "starting": runtime.starting,
                "startup_error": runtime.startup_error,
                "first_frame_ts": runtime.first_frame_ts,
                "stream_health": runtime.stream_health(),
                "recording_active": runtime.recording_active,
                "recording_file": runtime.recording_rgb_path.name if runtime.recording_rgb_path is not None else None,
                "recording_session": runtime.recording_session_dir.name if runtime.recording_session_dir is not None else None,
                "recording_rrd": runtime.recording_rrd_path.name if runtime.recording_rrd_path is not None else None,
                "recording_state": runtime.recording_state,
                "logs": logs,
                "depth_points": runtime.depth_points,
                "depth_summary": runtime.depth_summary,
                "rgb_frame": rgb_b64,
                "depth_frame": depth_b64,
            }
            await ws.send_json(payload)
            # Drastically reduced from 0.15 to 0.033 to allow the UI to update at 30 FPS and eliminate perceived visual latency
            await asyncio.sleep(0.033)
    except WebSocketDisconnect:
        return


# --- Serve frontend UI from tebs_ui/dist ---
_UI_DIST = Path(__file__).resolve().parent / "tebs_ui" / "dist"
if _UI_DIST.is_dir():
    @app.get("/", include_in_schema=False)
    def serve_index():
        index_file = _UI_DIST / "index.html"
        if index_file.exists():
            return StaticFileResponse(str(index_file))
        return {"error": "Frontend not built"}

    app.mount("/", StaticFiles(directory=str(_UI_DIST), html=True), name="frontend")
