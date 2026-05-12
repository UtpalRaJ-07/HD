"""Comprehensive error logging and reporting for OAK-D deployment."""
import sys
import traceback
import platform
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
import json


class ErrorLogger:
    """Centralized error logging with detailed context."""
    
    def __init__(self, log_dir: Optional[Path] = None):
        if log_dir is None:
            log_dir = Path(__file__).resolve().parent / "error_logs"
        self.log_dir = log_dir
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.error_count = 0
    
    def log_error(
        self,
        error: Exception,
        context: str = "",
        additional_info: Optional[Dict[str, Any]] = None
    ) -> Path:
        """Log an error with full context and traceback.
        
        Args:
            error: The exception that occurred
            context: Description of what was happening when error occurred
            additional_info: Any additional context (config, state, etc.)
        
        Returns:
            Path to the error log file
        """
        self.error_count += 1
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Create error report
        report = {
            "timestamp": timestamp,
            "session_id": self.session_id,
            "error_number": self.error_count,
            "context": context,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "traceback": traceback.format_exc(),
            "system_info": self._get_system_info(),
            "additional_info": additional_info or {}
        }
        
        # Save to JSON file
        filename = f"error_{self.session_id}_{self.error_count:03d}.json"
        json_path = self.log_dir / filename
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, default=str)
        
        # Also save human-readable version
        txt_filename = f"error_{self.session_id}_{self.error_count:03d}.txt"
        txt_path = self.log_dir / txt_filename
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(self._format_error_report(report))
        
        # Print to console
        print(f"\n{'='*80}")
        print(f"ERROR #{self.error_count} LOGGED: {txt_path}")
        print(f"{'='*80}")
        print(self._format_error_report(report))
        print(f"{'='*80}\n")
        
        return txt_path
    
    def _get_system_info(self) -> Dict[str, Any]:
        """Gather system information for error context."""
        info = {
            "platform": platform.system(),
            "platform_release": platform.release(),
            "platform_version": platform.version(),
            "architecture": platform.machine(),
            "processor": platform.processor(),
            "python_version": sys.version,
            "python_executable": sys.executable,
        }
        
        # Try to detect Raspberry Pi
        try:
            if Path("/proc/cpuinfo").exists():
                with open("/proc/cpuinfo", "r") as f:
                    cpuinfo = f.read()
                    info["is_raspberry_pi"] = "Raspberry Pi" in cpuinfo or "BCM" in cpuinfo
        except Exception:
            pass
        
        # Try to get DepthAI version
        try:
            import depthai as dai
            info["depthai_version"] = dai.__version__
        except Exception as e:
            info["depthai_version"] = f"Error: {e}"
        
        # Try to get USB devices
        try:
            import subprocess
            result = subprocess.run(
                ["lsusb"] if platform.system() != "Windows" else ["wmic", "path", "Win32_USBHub", "get", "DeviceID"],
                capture_output=True,
                text=True,
                timeout=5
            )
            info["usb_devices"] = result.stdout if result.returncode == 0 else "Error getting USB devices"
        except Exception as e:
            info["usb_devices"] = f"Error: {e}"
        
        return info
    
    def _format_error_report(self, report: Dict[str, Any]) -> str:
        """Format error report as human-readable text."""
        lines = [
            f"ERROR REPORT",
            f"=" * 80,
            f"Timestamp: {report['timestamp']}",
            f"Session ID: {report['session_id']}",
            f"Error Number: {report['error_number']}",
            f"",
            f"CONTEXT:",
            f"{report['context']}",
            f"",
            f"ERROR:",
            f"Type: {report['error_type']}",
            f"Message: {report['error_message']}",
            f"",
            f"TRACEBACK:",
            f"{report['traceback']}",
            f"",
            f"SYSTEM INFO:",
        ]
        
        for key, value in report['system_info'].items():
            lines.append(f"  {key}: {value}")
        
        if report['additional_info']:
            lines.append(f"")
            lines.append(f"ADDITIONAL INFO:")
            for key, value in report['additional_info'].items():
                lines.append(f"  {key}: {value}")
        
        lines.append(f"")
        lines.append(f"=" * 80)
        lines.append(f"To share this error:")
        lines.append(f"1. Copy this entire file")
        error_filename = f"error_{report['session_id']}_{report['error_number']:03d}.txt"
        lines.append(f"2. Or share: {self.log_dir / error_filename}")
        lines.append(f"=" * 80)
        
        return "\n".join(lines)
    
    def get_error_summary(self) -> str:
        """Get summary of all errors in this session."""
        error_files = sorted(self.log_dir.glob(f"error_{self.session_id}_*.txt"))
        
        if not error_files:
            return "No errors logged in this session."
        
        summary = [
            f"ERROR SUMMARY - Session {self.session_id}",
            f"=" * 80,
            f"Total errors: {len(error_files)}",
            f"",
            f"Error files:",
        ]
        
        for error_file in error_files:
            summary.append(f"  - {error_file.name}")
        
        summary.append(f"")
        summary.append(f"Location: {self.log_dir}")
        summary.append(f"=" * 80)
        
        return "\n".join(summary)


# Global error logger instance
_global_logger: Optional[ErrorLogger] = None


def get_error_logger() -> ErrorLogger:
    """Get or create the global error logger instance."""
    global _global_logger
    if _global_logger is None:
        _global_logger = ErrorLogger()
    return _global_logger


def log_error(
    error: Exception,
    context: str = "",
    additional_info: Optional[Dict[str, Any]] = None
) -> Path:
    """Convenience function to log an error using the global logger."""
    logger = get_error_logger()
    return logger.log_error(error, context, additional_info)


def safe_execute(func, context: str = "", default_return=None, **kwargs):
    """Execute a function with automatic error logging.
    
    Args:
        func: Function to execute
        context: Description of what the function does
        default_return: Value to return if function fails
        **kwargs: Arguments to pass to the function
    
    Returns:
        Function result or default_return if error occurs
    """
    try:
        return func(**kwargs)
    except Exception as e:
        log_error(e, context=context or f"Executing {func.__name__}", additional_info=kwargs)
        return default_return


def print_error_summary():
    """Print summary of all errors in current session."""
    logger = get_error_logger()
    print(logger.get_error_summary())


# Example usage in code:
"""
from error_logger import log_error, safe_execute

# Method 1: Manual try-catch with logging
try:
    device = dai.Device(pipeline)
except Exception as e:
    log_error(
        e,
        context="Creating OAK-D device with pipeline",
        additional_info={
            "usb_mode": "USB2",
            "pipeline_config": "RGB+NN+DEPTH"
        }
    )
    raise

# Method 2: Safe execution wrapper
result = safe_execute(
    dai.Device,
    context="Creating OAK-D device",
    default_return=None,
    pipeline=pipeline
)
"""
