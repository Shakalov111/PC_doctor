from __future__ import annotations

import psutil

from .base import Collector


class MemoryCollector(Collector):
    name = "memory"

    def collect(self) -> dict:
        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()

        processes = []
        for proc in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                info = proc.info
                memory_info = info.get("memory_info")
                rss = memory_info.rss if memory_info else 0
                processes.append({
                    "pid": info.get("pid"),
                    "name": info.get("name") or "Unknown",
                    "memory_mb": round(rss / (1024 ** 2), 1),
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        processes.sort(key=lambda item: item["memory_mb"], reverse=True)
        return {
            "total_mb": round(vm.total / (1024 ** 2), 1),
            "available_mb": round(vm.available / (1024 ** 2), 1),
            "used_percent": round(vm.percent, 1),
            "swap_total_mb": round(swap.total / (1024 ** 2), 1),
            "swap_used_mb": round(swap.used / (1024 ** 2), 1),
            "swap_percent": round(swap.percent, 1),
            "top_processes": processes[:10],
        }
