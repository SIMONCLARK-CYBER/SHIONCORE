import os
import time
import shutil
import logging
import psutil

logger = logging.getLogger("SHION_CORE.monitor")

_started_at = time.monotonic()
_process = psutil.Process(os.getpid())


def get_system_stats() -> dict:
    try:
        memory = psutil.virtual_memory()
        disk = shutil.disk_usage(os.getcwd())

        return {
            "status": "online",
            "cpu_percent": psutil.cpu_percent(interval=0.2),
            "ram_total_mb": round(memory.total / 1024**2, 2),
            "ram_used_mb": round(memory.used / 1024**2, 2),
            "ram_percent": memory.percent,
            "disk_total_gb": round(disk.total / 1024**3, 2),
            "disk_used_gb": round(disk.used / 1024**3, 2),
            "disk_percent": round(
                disk.used / disk.total * 100, 2
            ) if disk.total else 0,
            "process_ram_mb": round(
                _process.memory_info().rss / 1024**2, 2
            ),
            "process_uptime_seconds": round(
                time.monotonic() - _started_at, 2
            ),
        }

    except Exception:
        logger.exception("System monitoring failed")
        return {
            "status": "error",
            "message": "Unable to collect system statistics",
        }