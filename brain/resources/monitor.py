"""SHALINI Brain V1 — Real-time Resource Monitor using psutil."""

import os
import time
from typing import Dict, Any

try:
    import psutil
except ImportError:
    psutil = None


class ResourceMonitor:
    def __init__(self, pid=None):
        self._process = psutil.Process(pid if pid is not None else os.getpid()) if psutil else None
        self._start_time = time.time()
        self._peak_ram_mb = 0.0

    def snapshot(self) -> Dict[str, Any]:
        if not self._process:
            return {
                "available": False,
                "process_ram_mb": 0.0,
                "peak_ram_mb": 0.0,
                "cpu_percent": 0.0,
                "system_available_ram_mb": 0.0,
                "uptime_seconds": time.time() - self._start_time,
            }
        
        try:
            mem_info = self._process.memory_info()
            ram_mb = mem_info.rss / (1024 * 1024)
            peak_mb = getattr(mem_info, "peak_wset", mem_info.rss) / (1024 * 1024)
            self._peak_ram_mb = max(self._peak_ram_mb, peak_mb)
            
            cpu = self._process.cpu_percent(interval=None)
            sys_mem = psutil.virtual_memory()
            avail_mb = sys_mem.available / (1024 * 1024)
            
            return {
                "available": True,
                "pid": self._process.pid,
                "process_ram_mb": round(ram_mb, 2),
                "peak_ram_mb": round(self._peak_ram_mb, 2),
                "cpu_percent": round(cpu, 1),
                "system_available_ram_mb": round(avail_mb, 2),
                "system_ram_total_mb": round(sys_mem.total / (1024 * 1024), 2),
                "uptime_seconds": round(time.time() - self._start_time, 2),
            }
        except Exception as e:
            return {
                "available": False,
                "error": str(e),
                "process_ram_mb": 0.0,
                "peak_ram_mb": self._peak_ram_mb,
            }

    def reset_peak(self):
        self._peak_ram_mb = 0.0
