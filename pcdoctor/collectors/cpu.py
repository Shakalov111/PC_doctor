from __future__ import annotations

import psutil

from .base import Collector


class CPUCollector(Collector):
    name = "cpu"

    def collect(self) -> dict:
        # interval gives psutil time to calculate a meaningful utilization sample.
        per_core = psutil.cpu_percent(interval=1, percpu=True)
        frequency = psutil.cpu_freq()
        return {
            "logical_cores": psutil.cpu_count(logical=True),
            "physical_cores": psutil.cpu_count(logical=False),
            "usage_percent": round(sum(per_core) / len(per_core), 1) if per_core else None,
            "per_core_percent": [round(value, 1) for value in per_core],
            "frequency_mhz": round(frequency.current, 1) if frequency else None,
        }
