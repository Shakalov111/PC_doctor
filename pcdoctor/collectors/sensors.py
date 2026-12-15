from __future__ import annotations

import psutil

from .base import Collector


class SensorsCollector(Collector):
    name = "sensors"

    def collect(self) -> dict:
        try:
            raw = psutil.sensors_temperatures(fahrenheit=False)
        except (AttributeError, OSError):
            raw = {}

        readings = []
        for chip, entries in (raw or {}).items():
            for entry in entries:
                readings.append({
                    "chip": chip,
                    "label": entry.label or chip,
                    "current_c": round(entry.current, 1) if entry.current is not None else None,
                    "high_c": round(entry.high, 1) if entry.high is not None else None,
                    "critical_c": round(entry.critical, 1) if entry.critical is not None else None,
                })
        return {"available": bool(readings), "readings": readings}
