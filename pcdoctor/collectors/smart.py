"""SMART disk health collector using Windows built-in tools.

Queries physical disk health and reliability counters via PowerShell
(Get-PhysicalDisk, Get-StorageReliabilityCounter) and WMI. No extra
components need to be installed -- everything is built into Windows 10/11.
"""

from __future__ import annotations

import subprocess
from typing import Any

from .base import Collector


class SMARTCollector(Collector):
    """Collect disk health and reliability information from Windows storage APIs."""

    name = "smart"

    def collect(self) -> dict[str, Any]:
        """Return disk health data, or an unavailable marker on failure."""
        result = self._query_physical_disks()
        if not result["available"]:
            return result
        counters = self._query_reliability_counters()
        result.update(counters)
        return result

    def _query_physical_disks(self) -> dict[str, Any]:
        """Query physical disk health status via PowerShell."""
        script = (
            "Get-PhysicalDisk | "
            "Select-Object FriendlyName, DeviceId, MediaType, Size, HealthStatus, "
            "OperationalStatus | ConvertTo-Json -Depth 3 -Compress"
        )
        try:
            proc = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True, text=True, timeout=15, check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"available": False, "reason": f"PowerShell invocation failed: {exc}"}

        if proc.returncode != 0:
            return {"available": False, "reason": proc.stderr.strip() or "Get-PhysicalDisk failed"}

        output = proc.stdout.strip()
        if not output:
            return {"available": True, "disks": [], "health_issues": []}

        try:
            parsed = __import__("json").loads(output)
        except __import__("json").JSONDecodeError:
            return {"available": False, "reason": "Could not parse Get-PhysicalDisk output"}

        disks = parsed if isinstance(parsed, list) else [parsed]
        health_issues = []
        normalized = []
        for disk in disks:
            health = str(disk.get("HealthStatus", "Unknown"))
            op_status = str(disk.get("OperationalStatus", "Unknown"))
            size_bytes = disk.get("Size")
            size_gb = round(size_bytes / (1024 ** 3), 2) if size_bytes else None
            normalized.append({
                "friendly_name": disk.get("FriendlyName", "Unknown"),
                "device_id": disk.get("DeviceId", "Unknown"),
                "media_type": disk.get("MediaType", "Unknown"),
                "size_gb": size_gb,
                "health_status": health,
                "operational_status": op_status,
            })
            if health not in ("Healthy",):
                health_issues.append({
                    "device_id": disk.get("DeviceId", "Unknown"),
                    "friendly_name": disk.get("FriendlyName", "Unknown"),
                    "health_status": health,
                    "operational_status": op_status,
                })

        return {
            "available": True,
            "disks": normalized,
            "health_issues": health_issues,
        }

    def _query_reliability_counters(self) -> dict[str, Any]:
        """Query storage reliability counters via PowerShell."""
        script = (
            "Get-StorageReliabilityCounter | "
            "Select-Object DeviceId, Temperature, ReadErrorsTotal, WriteErrorsTotal, "
            "PowerOnHours, PowerCycleCount | ConvertTo-Json -Depth 3 -Compress"
        )
        try:
            proc = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True, text=True, timeout=15, check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"reliability_available": False, "reliability_reason": str(exc)}

        if proc.returncode != 0 or not proc.stdout.strip():
            return {"reliability_available": False}

        try:
            parsed = __import__("json").loads(proc.stdout.strip())
        except __import__("json").JSONDecodeError:
            return {"reliability_available": False}

        counters = parsed if isinstance(parsed, list) else [parsed]
        return {
            "reliability_available": True,
            "reliability_counters": [
                {
                    "device_id": c.get("DeviceId", "Unknown"),
                    "temperature_c": c.get("Temperature"),
                    "read_errors_total": c.get("ReadErrorsTotal"),
                    "write_errors_total": c.get("WriteErrorsTotal"),
                    "power_on_hours": c.get("PowerOnHours"),
                    "power_cycle_count": c.get("PowerCycleCount"),
                }
                for c in counters
            ],
        }