"""Platform-specific configuration for OAK-D deployment."""
import os
import platform
import sys
from dataclasses import dataclass
from typing import Optional


@dataclass
class PlatformConfig:
    """Platform-specific OAK-D configuration."""
    is_raspberry_pi: bool
    force_usb2: bool
    rgb_fps: int
    nn_shaves: int
    nn_threads: int
    enable_lr_check: bool
    enable_subpixel: bool
    enable_extended_disparity: bool
    median_filter_mode: str  # "OFF", "KERNEL_3x3", "KERNEL_5x5", "KERNEL_7x7"
    max_restart_attempts: int
    restart_cooldown_base: float
    # Low-bandwidth mode options
    enable_depth_pipeline: bool  # Set to False to disable depth (saves ~50% USB bandwidth)
    use_grayscale_rgb: bool  # Set to True to use grayscale instead of RGB (saves ~66% bandwidth)


def detect_raspberry_pi() -> bool:
    """Detect if running on Raspberry Pi."""
    try:
        with open("/proc/cpuinfo", "r") as f:
            cpuinfo = f.read()
            return "Raspberry Pi" in cpuinfo or "BCM" in cpuinfo
    except FileNotFoundError:
        return False


def get_platform_config() -> PlatformConfig:
    """Get platform-specific configuration for OAK-D."""
    is_pi = detect_raspberry_pi()
    
    # Check environment variables for low-bandwidth modes
    disable_depth = os.environ.get("TEBS_DISABLE_DEPTH", "").strip() == "1"
    use_grayscale = os.environ.get("TEBS_USE_GRAYSCALE", "").strip() == "1"
    
    if is_pi:
        # Raspberry Pi: Conservative settings for stability
        return PlatformConfig(
            is_raspberry_pi=True,
            force_usb2=True,  # Force USB2 to avoid power brownouts
            rgb_fps=8,  # Lower FPS for stability
            nn_shaves=3,  # Use a blob target that is available from blobconverter
            nn_threads=1,
            enable_lr_check=True,
            enable_subpixel=False,  # Disabled for Pi stability
            enable_extended_disparity=True,  # OK if MedianFilter is OFF
            median_filter_mode="OFF",  # CRITICAL: Must be OFF with ExtendedDisparity on Pi
            max_restart_attempts=10,  # More attempts on Pi
            restart_cooldown_base=2.0,  # Longer cooldown between restarts
            enable_depth_pipeline=not disable_depth,  # Can be disabled to save bandwidth
            use_grayscale_rgb=use_grayscale,  # Can use grayscale to save bandwidth
        )
    else:
        # Windows/Desktop: Higher performance settings
        return PlatformConfig(
            is_raspberry_pi=False,
            force_usb2=False,  # Allow USB3 negotiation
            rgb_fps=15,  # Reduced from 30 to 15 to prevent DepthAI hardware memory crashes
            nn_shaves=3,
            nn_threads=1,
            enable_lr_check=True,
            enable_subpixel=False,
            enable_extended_disparity=True,
            median_filter_mode="OFF",  # Keep OFF for consistency
            max_restart_attempts=6,
            restart_cooldown_base=1.0,
            enable_depth_pipeline=not disable_depth,
            use_grayscale_rgb=use_grayscale,
        )


# Global platform config instance
PLATFORM_CONFIG = get_platform_config()


def print_platform_info() -> None:
    """Print platform detection info for debugging."""
    config = PLATFORM_CONFIG
    print(f"[PLATFORM] System: {platform.system()} {platform.machine()}")
    print(f"[PLATFORM] Python: {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    print(f"[PLATFORM] Raspberry Pi: {config.is_raspberry_pi}")
    print(f"[PLATFORM] USB Mode: {'USB2 (forced)' if config.force_usb2 else 'USB3 (auto)'}")
    print(f"[PLATFORM] RGB FPS: {config.rgb_fps}")
    print(f"[PLATFORM] NN Shaves: {config.nn_shaves}, Threads: {config.nn_threads}")
    print(f"[PLATFORM] Extended Disparity: {config.enable_extended_disparity}")
    print(f"[PLATFORM] Median Filter: {config.median_filter_mode}")
    print(f"[PLATFORM] Depth Pipeline: {'ENABLED' if config.enable_depth_pipeline else 'DISABLED (low-bandwidth mode)'}")
    print(f"[PLATFORM] RGB Mode: {'GRAYSCALE (low-bandwidth)' if config.use_grayscale_rgb else 'COLOR'}")
