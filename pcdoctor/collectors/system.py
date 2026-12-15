from __future__ import annotations

import platform
from datetime import datetime, timezone

import psutil

from .base import Collector


class SystemCollector(Collector):
    name = "system"

    def collect(self) -> dict:
        boot_time = datetime.fromtimestamp(psutil.boot_time(), tz=timezone.utc)
        uptime_seconds = max(0, int((datetime.now(timezone.utc) - boot_time).total_seconds()))
        try:
            battery = psutil.sensors_battery()
        except (OSError, NotImplementedError):
            battery = None
        battery_data = None
        if battery:
            battery_data = {
                "percent": round(battery.percent, 1),
                "plugged_in": battery.power_plugged,
                "seconds_left": battery.secsleft if battery.secsleft >= 0 else None,
            }

        return {
            "os": platform.system(),
            "os_release": platform.release(),
            "os_version": platform.version(),
            "machine": platform.machine(),
            "python_version": platform.python_version(),
            "boot_time_utc": boot_time.isoformat(timespec="seconds"),
            "uptime_hours": round(uptime_seconds / 3600, 1),
            "battery": battery_data,
        }
