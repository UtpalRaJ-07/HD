import argparse
from collections import deque
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Tuple, Any

import cv2
import depthai as dai
import numpy as np
import pyttsx3
from blobconverter import from_zoo
import threading

try:
    import pygame
except Exception:  # pragma: no cover
    pygame = None

try:
    import winsound
except Exception:  # pragma: no cover
    winsound = None

from platform_config import PLATFORM_CONFIG, print_platform_info
from error_logger import log_error, get_error_logger


PERSON_LABEL_ID = 15
ALERT_BGM_PATH = Path(__file__).resolve().parent / "Alert BGM" / "Siren.mpeg"
# Use platform-specific settings
OAKD_SAFE_RGB_FPS = PLATFORM_CONFIG.rgb_fps
OAKD_SAFE_NN_SHAVES = PLATFORM_CONFIG.nn_shaves
OAKD_SAFE_NN_THREADS = PLATFORM_CONFIG.nn_threads
OAKD_SAFE_LR_CHECK = PLATFORM_CONFIG.enable_lr_check


def resolve_alert_bgm_path() -> Optional[Path]:
    base_dir = Path(__file__).resolve().parent / "Alert BGM"
    preferred = ALERT_BGM_PATH
    if preferred.exists() and preferred.is_file():
        return preferred

    if not base_dir.exists() or not base_dir.is_dir():
        return None

    patterns = ("*.wav", "*.mp3", "*.mpeg", "*.ogg", "*.m4a")
    candidates = []
    for pattern in patterns:
        candidates.extend(sorted(base_dir.glob(pattern)))
    return candidates[0] if candidates else None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="OAK-D Lite live safety app (RGB + depth + person distance)"
    )
    parser.add_argument(
        "--alert-distance",
        type=float,
        default=3.0,
        help="Alert threshold in meters (default: 3.0)",
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=0.35,
        help="Minimum detection confidence in [0, 1] (default: 0.35)",
    )
    parser.add_argument(
        "--cooldown",
        type=float,
        default=2.5,
        help="Minimum seconds between spoken alerts (default: 2.5)",
    )
    parser.add_argument(
        "--max-depth",
        type=float,
        default=8.0,
        help="Depth panel max visualized range in meters (default: 8.0)",
    )
    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="Disable text-to-speech alerts",
    )
    parser.add_argument(
        "--startup-retries",
        type=int,
        default=3,
        help="How many times to retry device startup (default: 3)",
    )
    parser.add_argument(
        "--retry-delay",
        type=float,
        default=1.5,
        help="Seconds between startup retries (default: 1.5)",
    )
    return parser.parse_args()


def init_tts(disable_audio: bool) -> Optional[Any]:
    if disable_audio:
        return None
    try:
        import pyttsx3
        engine = pyttsx3.init()
        engine.setProperty("rate", 165)
        return engine
    except Exception as exc:  # pragma: no cover
        print(f"Audio init failed: {exc}")
        return None


def get_depthai_compat_error() -> Optional[str]:
    has_legacy_mobilenet = hasattr(dai, "node") and hasattr(dai.node, "MobileNetDetectionNetwork")
    if has_legacy_mobilenet:
        return None
    depthai_ver = getattr(dai, "__version__", "unknown")
    return (
        f"Installed depthai ({depthai_ver}) is incompatible with this app. "
        "Use depthai>=2.24,<3 in your environment."
    )


def build_graph(pipeline: dai.Pipeline, confidence_threshold: float, enable_depth: bool = True):
    cam_rgb = pipeline.create(dai.node.ColorCamera)
    mono_left = pipeline.create(dai.node.MonoCamera) if enable_depth else None
    mono_right = pipeline.create(dai.node.MonoCamera) if enable_depth else None
    stereo = pipeline.create(dai.node.StereoDepth) if enable_depth else None
    nn = pipeline.create(dai.node.MobileNetDetectionNetwork)
    xout_rgb = pipeline.create(dai.node.XLinkOut)
    xout_det = pipeline.create(dai.node.XLinkOut)
    xout_depth = pipeline.create(dai.node.XLinkOut) if enable_depth else None

    xout_rgb.setStreamName("rgb")
    xout_det.setStreamName("det")
    if xout_depth is not None:
        xout_depth.setStreamName("depth")

    cam_rgb.setBoardSocket(dai.CameraBoardSocket.CAM_A)
    cam_rgb.setPreviewSize(300, 300)
    cam_rgb.setResolution(dai.ColorCameraProperties.SensorResolution.THE_1080_P)
    cam_rgb.setInterleaved(False)
    cam_rgb.setColorOrder(dai.ColorCameraProperties.ColorOrder.BGR)
    cam_rgb.setFps(OAKD_SAFE_RGB_FPS)

    if mono_left is not None and mono_right is not None and stereo is not None:
        mono_left.setResolution(dai.MonoCameraProperties.SensorResolution.THE_400_P)
        mono_left.setBoardSocket(dai.CameraBoardSocket.CAM_B)
        mono_left.setFps(OAKD_SAFE_RGB_FPS)
        mono_right.setResolution(dai.MonoCameraProperties.SensorResolution.THE_400_P)
        mono_right.setBoardSocket(dai.CameraBoardSocket.CAM_C)
        mono_right.setFps(OAKD_SAFE_RGB_FPS)

        stereo.setDefaultProfilePreset(dai.node.StereoDepth.PresetMode.DEFAULT)
        stereo.setDepthAlign(dai.CameraBoardSocket.CAM_A)
        stereo.setSubpixel(PLATFORM_CONFIG.enable_subpixel)
        stereo.setLeftRightCheck(OAKD_SAFE_LR_CHECK)
        # ExtendedDisparity crashes the MyriadX on Raspberry Pi unless Median Filter is OFF!
        if PLATFORM_CONFIG.enable_extended_disparity:
            stereo.setExtendedDisparity(True)
        # CRITICAL: MedianFilter must be OFF when ExtendedDisparity is ON (Pi stability)
        if PLATFORM_CONFIG.median_filter_mode == "OFF":
            stereo.setMedianFilter(dai.MedianFilter.MEDIAN_OFF)
        elif PLATFORM_CONFIG.median_filter_mode == "KERNEL_3x3":
            stereo.setMedianFilter(dai.MedianFilter.KERNEL_3x3)
        elif PLATFORM_CONFIG.median_filter_mode == "KERNEL_5x5":
            stereo.setMedianFilter(dai.MedianFilter.KERNEL_5x5)
        elif PLATFORM_CONFIG.median_filter_mode == "KERNEL_7x7":
            stereo.setMedianFilter(dai.MedianFilter.KERNEL_7x7)

    nn.setConfidenceThreshold(confidence_threshold)
    nn.setBlobPath(str(Path(__file__).resolve().parent / "mobilenet-ssd.blob"))
    nn.setNumInferenceThreads(OAKD_SAFE_NN_THREADS)
    nn.input.setBlocking(False)

    if mono_left is not None and mono_right is not None and stereo is not None:
        mono_left.out.link(stereo.left)
        mono_right.out.link(stereo.right)
    cam_rgb.preview.link(nn.input)

    cam_rgb.preview.link(xout_rgb.input)
    nn.out.link(xout_det.input)
    if stereo is not None and xout_depth is not None:
        stereo.depth.link(xout_depth.input)

    return {"depth_enabled": bool(enable_depth)}


def estimate_distance_from_bbox(det, frame_h: int) -> Optional[float]:
    # RGB-only fallback: rough distance estimate from person's bbox height.
    # Effective focal length for 300x300 preview (center-cropped from 1080p on OAK-D Lite).
    FOCAL_LENGTH_PREVIEW = 360.0
    ASSUMED_HEIGHT_M = 1.65
    pixel_h = (det.ymax - det.ymin) * frame_h
    if pixel_h <= 1.0:
        return None
    distance_m = (ASSUMED_HEIGHT_M * FOCAL_LENGTH_PREVIEW) / pixel_h
    return max(0.2, min(20.0, distance_m))

def estimate_distance_m(depth_frame: np.ndarray, det) -> Optional[float]:
    if depth_frame is None or depth_frame.size == 0:
        return None

    dh, dw = depth_frame.shape[:2]
    
    # NN bounding boxes are normalized to the 'preview' frame (e.g., 300x300).
    # The preview is a center-cropped region of the full ISP frame to match its aspect ratio (1:1).
    # Since the depth frame aligns to the full ISP frame, we must map the coords back to the crop region.
    crop_size = min(dw, dh)
    offset_x = (dw - crop_size) // 2
    offset_y = (dh - crop_size) // 2
    
    x1 = int(det.xmin * crop_size) + offset_x
    y1 = int(det.ymin * crop_size) + offset_y
    x2 = int(det.xmax * crop_size) + offset_x
    y2 = int(det.ymax * crop_size) + offset_y

    x1 = max(0, min(dw - 1, x1))
    y1 = max(0, min(dh - 1, y1))
    x2 = max(0, min(dw - 1, x2))
    y2 = max(0, min(dh - 1, y2))

    box_w = x2 - x1
    box_h = y2 - y1

    # Extract the core torso area (center 40% width, 60% height) to avoid background edges
    rx1 = x1 + int(box_w * 0.3)
    rx2 = x2 - int(box_w * 0.3)
    ry1 = y1 + int(box_h * 0.2)
    ry2 = y2 - int(box_h * 0.2)

    if rx2 <= rx1 or ry2 <= ry1:
        rx1, rx2 = x1, x2
        ry1, ry2 = y1, y2

    roi = depth_frame[ry1:ry2, rx1:rx2]

    # Accept depths from 10cm to 20m
    valid = roi[(roi > 100) & (roi < 20000)]
    if valid.size < 10:
        return None

    # Find the foreground person cluster:
    # A person in the bounding box is usually the closest large object.
    # We take pixels between the 10th and 50th percentile of depth.
    # This ignores the background (50-100%) and ignores extremely close noise (0-10%).
    p10 = np.percentile(valid, 10)
    p50 = np.percentile(valid, 50)

    foreground = valid[(valid >= p10) & (valid <= p50)]
    if foreground.size == 0:
        mm = float(np.median(valid))
    else:
        mm = float(np.median(foreground))
        
    return mm / 1000.0


@dataclass
class StableDistanceFilter:
    """Asymmetric distance filter for safety-critical alerting.

    DECREASING distance (person approaching) → accept immediately.
    INCREASING distance (person receding or noise spike) → require
    multiple consecutive frames before accepting the jump.
    """
    history_size: int = 5
    hold_frames: int = 2
    max_jump_up_m: float = 1.5       # Max upward jump before outlier rejection
    outlier_accept_count: int = 4     # Frames an upward spike must persist
    _history: deque = field(default_factory=lambda: deque(maxlen=5))
    _last_stable: Optional[float] = None
    _miss_count: int = 0
    _outlier_count: int = 0

    def __post_init__(self) -> None:
        self._history = deque(maxlen=max(3, self.history_size))

    def reset(self) -> None:
        self._history.clear()
        self._last_stable = None
        self._miss_count = 0
        self._outlier_count = 0

    def update(self, candidate_m: Optional[float]) -> Optional[float]:
        if candidate_m is None:
            self._miss_count += 1
            if self._miss_count <= max(0, self.hold_frames):
                return self._last_stable
            self.reset()
            return None

        self._miss_count = 0

        if self._last_stable is not None:
            delta = candidate_m - self._last_stable

            if delta < 0:
                # ------ APPROACHING (closer) → accept immediately ------
                # Person is getting closer = more dangerous. React fast.
                self._outlier_count = 0
                self._history.clear()
                self._history.append(float(candidate_m))
                self._last_stable = float(candidate_m)
                return self._last_stable

            elif delta > self.max_jump_up_m:
                # ------ LARGE UPWARD SPIKE → reject until persistent ------
                if len(self._history) < self.history_size:
                    # Track is brand new, adapt quickly instead of rejecting
                    self._history.append(float(candidate_m))
                    stable = float(np.median(np.array(self._history, dtype=np.float32)))
                    self._last_stable = stable
                    return stable

                # Likely noise. Only accept if it persists for several frames.
                self._outlier_count += 1
                if self._outlier_count < max(1, self.outlier_accept_count):
                    return self._last_stable
                # Spike persisted long enough — accept it (person truly left).
                self._outlier_count = 0
                self._history.clear()  # Flush old history so median doesn't drag
                self._history.append(float(candidate_m))
                self._last_stable = float(candidate_m)
                return self._last_stable
            else:
                self._outlier_count = 0

        self._history.append(float(candidate_m))
        stable = float(np.median(np.array(self._history, dtype=np.float32)))
        self._last_stable = stable
        return stable


def speak_alert(engine: Optional[Any], text: str) -> None:
    if engine is None:
        return
    # pyttsx3.init() blocks the GIL for 1-2 seconds on Windows which freezes the camera frames!
    # Instead of TTS, we fall back to a quick non-blocking beep to avoid stalling the detector loop.
    try:
        import winsound
        winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
    except Exception:
        pass


class AlertBgmController:
    def __init__(self, audio_path: Path) -> None:
        self.audio_path = audio_path
        self._mixer_ready = False
        self._playing = False
        self._init_attempted = False
        self._play_mode: Optional[str] = None
        self._sound = None
        self._channel = None

    def _ensure_ready(self) -> bool:
        if self._mixer_ready:
            return True
        if self._init_attempted:
            return False
        self._init_attempted = True
        if pygame is None or not self.audio_path.exists():
            return False
        try:
            # Reduce buffer size from default 4096 to 64 to practically eliminate audio latency
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=64)
            try:
                pygame.mixer.music.load(str(self.audio_path))
                self._play_mode = "music"
                self._mixer_ready = True
                return True
            except Exception:
                # Some WAV variants fail with music streaming but play as Sound.
                self._sound = pygame.mixer.Sound(str(self.audio_path))
                self._play_mode = "sound"
                self._mixer_ready = True
                return True
        except Exception as exc:  # pragma: no cover
            print(f"BGM init failed: {exc}")
            return False

    def start(self) -> bool:
        if self._playing:
            return True
        if not self._ensure_ready():
            return False
        try:
            if self._play_mode == "music":
                pygame.mixer.music.play(loops=-1)
            else:
                self._channel = self._sound.play(loops=-1)
            self._playing = True
            return True
        except Exception as exc:  # pragma: no cover
            print(f"BGM playback failed: {exc}")
            return False

    def stop(self) -> None:
        if not self._mixer_ready or not self._playing:
            return
        try:
            if self._play_mode == "music":
                pygame.mixer.music.stop()
            elif self._channel is not None:
                self._channel.stop()
        except Exception:
            pass
        self._playing = False

    def close(self) -> None:
        self.stop()
        if not self._mixer_ready:
            return
        try:
            pygame.mixer.quit()
        except Exception:
            pass
        self._mixer_ready = False


def color_for_distance(distance_m: float, alert_distance: float) -> Tuple[int, int, int]:
    if distance_m <= alert_distance:
        return (0, 0, 255)
    if distance_m <= alert_distance * 1.5:
        return (0, 180, 255)
    return (0, 255, 0)


def to_depth_vis(depth_frame, max_depth_m: float):
    if depth_frame is None or not isinstance(depth_frame, np.ndarray) or depth_frame.size == 0:
        # Return a small blank BGR image so callers always get a valid frame.
        return np.zeros((300, 300, 3), dtype=np.uint8)

    max_mm = int(max_depth_m * 1000)
    clipped = depth_frame.astype(np.float32)
    clipped[clipped > max_mm] = max_mm

    # Avoid division by zero when all values are identical.
    vmin = float(np.min(clipped))
    vmax = float(np.max(clipped))
    if vmax - vmin < 1.0:
        scaled = np.zeros_like(clipped, dtype=np.uint8)
    else:
        scaled = ((clipped - vmin) / (vmax - vmin) * 255.0).astype(np.uint8)

    return cv2.applyColorMap(scaled, cv2.COLORMAP_TURBO)


def get_latest_packet(output_queue):
    packet = output_queue.tryGet()
    if packet is None:
        return None

    # Drain backlog so decisions use the freshest frame and detections.
    while True:
        newer = output_queue.tryGet()
        if newer is None:
            return packet
        packet = newer


def draw_status_bar(
    frame,
    scan_enabled: bool,
    audio_enabled: bool,
    person_count: int,
    nearest_person_m: Optional[float],
    alert_distance: float,
) -> None:
    h, w = frame.shape[:2]
    cv2.rectangle(frame, (0, h - 44), (w, h), (20, 20, 20), -1)

    scan_text = "SCAN ON" if scan_enabled else "SCAN PAUSED"
    audio_text = "AUDIO ON" if audio_enabled else "AUDIO OFF"
    nearest_text = f"{nearest_person_m:.2f}m" if nearest_person_m is not None else "n/a"
    risk_text = "DANGER" if nearest_person_m is not None and nearest_person_m <= alert_distance else "SAFE"
    risk_color = (0, 0, 255) if risk_text == "DANGER" else (0, 220, 0)

    cv2.putText(frame, scan_text, (12, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (240, 240, 240), 2)
    cv2.putText(frame, audio_text, (160, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (240, 240, 240), 2)
    cv2.putText(frame, f"Persons: {person_count}", (300, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (240, 240, 240), 2)
    cv2.putText(frame, f"Nearest: {nearest_text}", (450, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (240, 240, 240), 2)
    cv2.putText(frame, risk_text, (w - 110, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.7, risk_color, 2)


def draw_help(frame) -> None:
    lines = [
        "Keys: q=quit | s=start/stop scan | m=mute/unmute | h=toggle help",
    ]
    y = 28
    for line in lines:
        cv2.putText(frame, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 2)
        y += 24


def print_recovery_steps(error_text: str) -> None:
    print("DepthAI startup failed:", error_text)
    print("Quick fix steps:")
    print("1) Close all Python/DepthAI apps that may use OAK-D.")
    print("2) Unplug OAK-D Lite, wait 3 seconds, plug into USB 3.0 again.")
    print("3) Re-run this app.")
    print("4) If still failing, reboot Windows once.")


def main() -> int:
    args = parse_args()
    
    # Print platform detection info
    print_platform_info()
    
    # Initialize error logger
    error_logger = get_error_logger()
    print(f"[APP] Error logging enabled: {error_logger.log_dir}")
    
    compat_error = get_depthai_compat_error()
    if compat_error is not None:
        print(compat_error)
        return 1

    engine = init_tts(args.no_audio)
    audio_enabled = not args.no_audio
    if audio_enabled and engine is None:
        print("Voice engine unavailable. Continuing with BGM/beep alerts.")
    bgm_path = resolve_alert_bgm_path()
    if audio_enabled and bgm_path is None:
        print("BGM file not found. Put .wav/.mp3/.mpeg/.ogg/.m4a in Alert BGM folder.")
        bgm_path = ALERT_BGM_PATH
    elif audio_enabled and bgm_path is not None:
        print(f"BGM source: {bgm_path}")
    alert_bgm = AlertBgmController(bgm_path or ALERT_BGM_PATH)
    nearest_filter = StableDistanceFilter(history_size=3, hold_frames=1, max_jump_m=2.5, outlier_accept_count=1)

    pipeline = None
    device = None
    q_rgb = None
    q_det = None
    q_depth = None
    last_error: Optional[RuntimeError] = None
    for attempt in range(1, max(1, args.startup_retries) + 1):
        try:
            pipeline = dai.Pipeline()
            build_graph(pipeline, args.confidence)
            try:
                # Platform-specific USB speed handling
                if PLATFORM_CONFIG.force_usb2:
                    # Force USB2 (HIGH) on Raspberry Pi to avoid power brownouts
                    device = dai.Device(pipeline, maxUsbSpeed=dai.UsbSpeed.HIGH)
                    print("[PLATFORM] Using USB2 mode (forced for Pi stability)")
                else:
                    # Allow USB3 negotiation on Windows/Desktop
                    try:
                        device = dai.Device(pipeline)
                    except RuntimeError:
                        # Fallback to USB2 if USB3 fails
                        device = dai.Device(pipeline, maxUsbSpeed=dai.UsbSpeed.HIGH)
                        print("[PLATFORM] Fallback to USB2 mode")
            except RuntimeError:
                # Final fallback
                device = dai.Device(pipeline, maxUsbSpeed=dai.UsbSpeed.HIGH)
            q_rgb = device.getOutputQueue("rgb", maxSize=2, blocking=False)
            q_det = device.getOutputQueue("det", maxSize=2, blocking=False)
            q_depth = device.getOutputQueue("depth", maxSize=2, blocking=False)
            break
        except RuntimeError as exc:
            last_error = exc
            print(f"Startup attempt {attempt} failed: {exc}")
            log_error(
                exc,
                context=f"OAK-D device startup attempt {attempt}/{max(1, args.startup_retries)}",
                additional_info={
                    "platform": "Pi" if PLATFORM_CONFIG.is_raspberry_pi else "Desktop",
                    "usb_mode": "USB2" if PLATFORM_CONFIG.force_usb2 else "USB3",
                    "rgb_fps": OAKD_SAFE_RGB_FPS,
                    "confidence": args.confidence,
                    "attempt": attempt,
                }
            )
            if attempt < max(1, args.startup_retries):
                time.sleep(max(0.0, args.retry_delay))

    if pipeline is None or device is None or q_rgb is None or q_det is None or q_depth is None:
        print_recovery_steps(str(last_error) if last_error else "Unknown startup error")
        if last_error:
            log_error(
                last_error,
                context="OAK-D device startup failed after all retries",
                additional_info={
                    "platform": "Pi" if PLATFORM_CONFIG.is_raspberry_pi else "Desktop",
                    "retries": max(1, args.startup_retries),
                }
            )
        print(f"\n[APP] Error logs saved to: {error_logger.log_dir}")
        print("[APP] Share error log files when asking for help!")
        return 1

    try:
        print("Pipeline started. Waiting for camera frames...")

        startup_deadline = time.time() + 10.0
        first_frame_seen = False
        last_alert_time = 0.0
        last_log_time = 0.0
        was_in_danger = False
        scan_enabled = True
        show_help = True

        while True:
            in_rgb = get_latest_packet(q_rgb)
            if in_rgb is None:
                if not first_frame_seen and time.time() >= startup_deadline:
                    print("No RGB frames received within 10s. Stopping monitor to avoid hang.")
                    print_recovery_steps("No camera frames")
                    return 1
                cv2.waitKey(1)
                continue

            first_frame_seen = True
            frame = in_rgb.getCvFrame()
            h, w = frame.shape[:2]

            in_depth = get_latest_packet(q_depth)
            depth_frame = in_depth.getFrame() if in_depth is not None else None
            if depth_frame is None:
                depth_vis = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            else:
                depth_vis = to_depth_vis(depth_frame, args.max_depth)

            in_det = get_latest_packet(q_det)
            detections = in_det.detections if in_det is not None else []

            person_count = 0
            nearest_person_m_raw: Optional[float] = None

            if scan_enabled:
                for det in detections:
                    if det.label != PERSON_LABEL_ID:
                        continue

                    x1 = max(0, min(w - 1, int(det.xmin * w)))
                    y1 = max(0, min(h - 1, int(det.ymin * h)))
                    x2 = max(0, min(w - 1, int(det.xmax * w)))
                    y2 = max(0, min(h - 1, int(det.ymax * h)))

                    distance_m = estimate_distance_m(depth_frame, det)
                    if distance_m is None:
                        # Fallback keeps detections visible even when a local depth ROI is invalid.
                        distance_m = estimate_distance_from_bbox(det, h)
                    if distance_m is None:
                        continue

                    person_count += 1
                    if nearest_person_m_raw is None or distance_m < nearest_person_m_raw:
                        nearest_person_m_raw = distance_m

                    color = color_for_distance(distance_m, args.alert_distance)
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(
                        frame,
                        f"person {distance_m:.2f}m",
                        (x1, max(20, y1 - 10)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.55,
                        color,
                        2,
                    )

            nearest_person_m = nearest_filter.update(nearest_person_m_raw)

            in_danger = (
                scan_enabled
                and audio_enabled
                and nearest_person_m is not None
                and nearest_person_m <= args.alert_distance
            )
            if in_danger:
                if (not was_in_danger) and (time.time() - last_alert_time) >= args.cooldown:
                    if engine is not None:
                        speak_alert(engine, "Do not move the truck. Person detected nearby.")
                    elif winsound is not None:
                        try:
                            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                        except Exception as exc:  # pragma: no cover
                            print(f"Windows beep failed: {exc}")
                    last_alert_time = time.time()
                alert_bgm.start()
            else:
                alert_bgm.stop()
            was_in_danger = in_danger

            if not scan_enabled:
                nearest_filter.reset()

            if time.time() - last_log_time >= 1.0:
                nearest_text = f"{nearest_person_m:.2f}m" if nearest_person_m is not None else "n/a"
                print(f"Scan={'ON' if scan_enabled else 'OFF'} | Persons={person_count} | Nearest={nearest_text}")
                last_log_time = time.time()

            draw_status_bar(
                frame,
                scan_enabled=scan_enabled,
                audio_enabled=audio_enabled,
                person_count=person_count,
                nearest_person_m=nearest_person_m,
                alert_distance=args.alert_distance,
            )
            if show_help:
                draw_help(frame)

            depth_panel = cv2.resize(depth_vis, (w, h))
            cv2.putText(depth_panel, "DEPTH VIEW", (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            rgb_panel = frame.copy()
            cv2.putText(rgb_panel, "RGB + HUMAN CHECK", (10, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

            combined = cv2.hconcat([rgb_panel, depth_panel])
            cv2.imshow("OAK-D Safety Monitor", combined)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("s"):
                scan_enabled = not scan_enabled
            if key == ord("m"):
                audio_enabled = not audio_enabled
            if key == ord("h"):
                show_help = not show_help

    except Exception as exc:
        print(f"\n[ERROR] Unexpected error in main loop: {exc}")
        log_error(
            exc,
            context="Main detection loop",
            additional_info={
                "platform": "Pi" if PLATFORM_CONFIG.is_raspberry_pi else "Desktop",
                "alert_distance": args.alert_distance,
                "confidence": args.confidence,
            }
        )
        print(f"\n[APP] Error logs saved to: {error_logger.log_dir}")
        print("[APP] Share error log files when asking for help!")
        return 1
    finally:
        alert_bgm.close()
        cv2.destroyAllWindows()
        if device is not None:
            try:
                device.close()
            except Exception as exc:
                log_error(exc, context="Closing OAK-D device")

    print(f"\n[APP] Session complete. Error logs: {error_logger.log_dir}")
    if error_logger.error_count > 0:
        print(error_logger.get_error_summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
