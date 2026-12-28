
import os
import time
import shutil
import logging

logger = logging.getLogger("SHION_CORE.monitor")

_started_at = time.monotonic()


def get_system_stats() -> dict:
    try:
        import psutil

        memory = psutil.virtual_memory()
        cpu = psutil.cpu_percent(interval=0.2)
        disk = shutil.disk_usage(os.getcwd())

        return {
            "cpu_percent": cpu,
            "ram_total_mb": round(memory.total / 1024**2, 2),
            "ram_used_mb": round(memory.used / 1024**2, 2),
            "ram_percent": memory.percent,
            "disk_total_gb": round(disk.total / 1024**3, 2),
            "disk_used_gb": round(disk.used / 1024**3, 2),
            "disk_percent": round(
                disk.used / disk.total * 100, 2
            ) if disk.total else 0,
            "process_uptime_seconds": round(
                time.monotonic() - _started_at, 2
            ),
        }

    except ImportError:
        logger.exception("psutil is not installed")
        return {
            "error": "psutil is not installed"
        }

    except Exception:
        logger.exception("System monitoring failed")
        return {
            "error": "Unable to collect system statistics"
        }
