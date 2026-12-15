from __future__ import annotations

import psutil

from .base import Collector


class DiskCollector(Collector):
    name = "disks"

    def collect(self) -> dict:
        partitions = []
        for partition in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                partitions.append({
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "filesystem": partition.fstype or "Unknown",
                    "total_gb": round(usage.total / (1024 ** 3), 2),
                    "used_gb": round(usage.used / (1024 ** 3), 2),
                    "free_gb": round(usage.free / (1024 ** 3), 2),
                    "used_percent": round(usage.percent, 1),
                })
            except (PermissionError, OSError):
                continue

        io = psutil.disk_io_counters()
        io_data = None
        if io:
            io_data = {
                "read_mb": round(io.read_bytes / (1024 ** 2), 1),
                "write_mb": round(io.write_bytes / (1024 ** 2), 1),
                "read_count": io.read_count,
                "write_count": io.write_count,
            }
        return {"partitions": partitions, "io_counters": io_data}
