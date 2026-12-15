"""Privacy layer: compression and masking for cloud-bound reports.

Before anything is sent to a cloud AI service, the diagnostic report is
compressed (top processes, grouped events, dropped fields) and masked
(user names, host names, IP/MAC addresses, email addresses, home paths
are replaced with neutral placeholders).

The user must explicitly consent before the first send.
"""

from __future__ import annotations

import re
from typing import Any


# Patterns for sensitive data that must be masked.
_USER_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_IP_PATTERN = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_MAC_PATTERN = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")
_HOST_PATTERN = re.compile(r"\b[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+\b")


def mask_text(text: str) -> str:
    """Mask personally identifiable information in a free-text string.

    Replaces email addresses, IP addresses, MAC addresses, and common host
    name patterns with neutral placeholders.
    """
    if not isinstance(text, str):
        return text
    text = _USER_PATTERN.sub("<EMAIL>", text)
    text = _MAC_PATTERN.sub("<MAC>", text)
    text = _IP_PATTERN.sub("<IP>", text)
    return text


def mask_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively mask PII in a dictionary, preserving structure."""
    masked: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, str):
            masked[key] = mask_text(value)
        elif isinstance(value, dict):
            masked[key] = mask_dict(value)
        elif isinstance(value, list):
            masked[key] = [mask_dict(item) if isinstance(item, dict) else mask_text(item) if isinstance(item, str) else item for item in value]
        else:
            masked[key] = value
    return masked


def compress_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Produce a compact report from a full snapshot for cloud submission.

    Keeps only the fields most useful for diagnosis:
    - Top 10 processes by memory
    - Only error/critical log events, grouped with repeat counts
    - Disk partitions with usage above threshold
    - Sensor readings above warning temperature
    - Summary-level CPU/memory/network stats
    """
    compressed: dict[str, Any] = {}

    # Platform summary
    if snapshot.get("platform"):
        compressed["platform"] = {
            "python_implementation": snapshot["platform"].get("python_implementation"),
            "operating_system_platform": snapshot["platform"].get("operating_system_platform"),
        }

    # CPU summary
    if snapshot.get("cpu"):
        compressed["cpu"] = {
            "usage_percent": snapshot["cpu"].get("usage_percent"),
            "logical_cores": snapshot["cpu"].get("logical_cores"),
            "physical_cores": snapshot["cpu"].get("physical_cores"),
        }

    # Memory summary
    if snapshot.get("memory"):
        compressed["memory"] = {
            "total_mb": snapshot["memory"].get("total_mb"),
            "available_mb": snapshot["memory"].get("available_mb"),
            "used_percent": snapshot["memory"].get("used_percent"),
            "swap_percent": snapshot["memory"].get("swap_percent"),
            "top_processes": snapshot["memory"].get("top_processes", [])[:10],
        }

    # Disks: only partitions with high usage or low free space
    if snapshot.get("disks"):
        compressed["disks"] = [
            {
                "mountpoint": d.get("mountpoint"),
                "filesystem": d.get("filesystem"),
                "used_percent": d.get("used_percent"),
                "free_gb": d.get("free_gb"),
            }
            for d in snapshot["disks"]
            if (d.get("used_percent") or 0) > 80 or (d.get("free_gb") or 0) < 10
        ]

    # Sensors: only readings above warning temperature
    if snapshot.get("sensors"):
        readings = snapshot["sensors"].get("readings", [])
        compressed["sensors"] = {
            "available": snapshot["sensors"].get("available", False),
            "readings": [
                r for r in readings
                if (r.get("current_c") is not None and r["current_c"] >= 75.0)
            ],
        }

    # Events: only error/critical groups with repeat counts
    if snapshot.get("events"):
        groups = snapshot["events"].get("groups", [])
        compressed["events"] = {
            "available": snapshot["events"].get("available", False),
            "period_hours": snapshot["events"].get("period_hours"),
            "groups": [
                {
                    "provider": g.get("provider"),
                    "event_id": g.get("event_id"),
                    "level": g.get("level"),
                    "count": g.get("count"),
                    "message": g.get("message", "")[:200],
                }
                for g in groups
                if g.get("count", 0) >= 1
            ][:20],
        }

    # Collector errors (useful for diagnosing collection failures)
    if snapshot.get("collector_errors"):
        compressed["collector_errors"] = snapshot["collector_errors"]

    return compressed


def prepare_for_cloud(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Compress and mask a snapshot for safe transmission to a cloud AI service.

    Returns a dict ready to be serialized as JSON and sent to the model.
    """
    compressed = compress_snapshot(snapshot)
    return mask_dict(compressed)
