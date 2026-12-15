from __future__ import annotations

import json
import subprocess
from datetime import datetime, timedelta, timezone

from .base import Collector


class WindowsEventLogCollector(Collector):
    name = "events"

    def collect(self) -> dict:
        if __import__("platform").system() != "Windows":
            return {"available": False, "reason": "Windows Event Log is available only on Windows."}

        since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        # Get-WinEvent is built into Windows. The query is read-only.
        script = (
            "$since = [datetime]::Parse('" + since + "'); "
            "Get-WinEvent -FilterHashtable @{LogName='System'; "
            "Level=@(1,2); StartTime=$since} -MaxEvents 200 -ErrorAction SilentlyContinue | "
            "Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message | "
            "ConvertTo-Json -Depth 3 -Compress"
        )
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=20, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode != 0:
            message = result.stderr.strip() or "PowerShell could not read the System event log."
            return {"available": False, "reason": message[:300]}

        output = result.stdout.strip()
        if not output:
            events = []
        else:
            parsed = json.loads(output)
            events = parsed if isinstance(parsed, list) else [parsed]

        # Group repeated entries by provider + event ID + level.
        grouped = {}
        for event in events:
            key = (
                str(event.get("ProviderName", "Unknown")),
                str(event.get("Id", "Unknown")),
                str(event.get("LevelDisplayName", "Unknown")),
            )
            if key not in grouped:
                grouped[key] = {
                    "provider": key[0], "event_id": key[1], "level": key[2],
                    "count": 0, "last_seen": str(event.get("TimeCreated", "")),
                    "message": str(event.get("Message", ""))[:500],
                }
            grouped[key]["count"] += 1

        return {"available": True, "period_hours": 24, "groups": list(grouped.values())}
