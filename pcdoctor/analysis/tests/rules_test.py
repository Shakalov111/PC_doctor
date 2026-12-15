"""Unit tests for pcdoctor.analysis.rules."""

from __future__ import annotations

from pcdoctor.analysis.models import SystemSnapshot
from pcdoctor.analysis.rules import analyze


def test_analyze_with_disks_as_list() -> None:
    """_check_disks should support disks as a plain list of partition dicts."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        disks=[
            {"mountpoint": "C:", "used_percent": 96, "free_gb": 2},
            {"mountpoint": "D:", "used_percent": 88, "free_gb": 10},
        ],
    )
    issues = analyze(snapshot)
    assert any(i.title == "Low free disk space (C:)" for i in issues)
    assert any(i.title == "Low free disk space (D:)" for i in issues)


def test_analyze_with_disks_as_dict_partitions() -> None:
    """_check_disks should support disks as a dict with a "partitions" key."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        disks={"partitions": [
            {"mountpoint": "C:", "used_percent": 96, "free_gb": 2},
            {"mountpoint": "D:", "used_percent": 88, "free_gb": 10},
        ]},
    )
    issues = analyze(snapshot)
    assert any(i.title == "Low free disk space (C:)" for i in issues)
    assert any(i.title == "Low free disk space (D:)" for i in issues)


def test_analyze_sensor_high_c_threshold() -> None:
    """_check_temperatures should respect sensor high_c threshold."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        sensors={"readings": [
            {"label": "CPU Temp", "current_c": 90, "high_c": 80, "critical_c": 95},
        ]},
    )
    issues = analyze(snapshot)
    assert any(i.title == "High temperature: CPU Temp" for i in issues)


def test_analyze_sensor_critical_c_threshold() -> None:
    """_check_temperatures should respect sensor critical_c threshold."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        sensors={"readings": [
            {"label": "CPU Temp", "current_c": 96, "high_c": 80, "critical_c": 95},
        ]},
    )
    issues = analyze(snapshot)
    assert any(i.title == "Critical temperature: CPU Temp" for i in issues)


def test_analyze_sensor_below_threshold() -> None:
    """_check_temperatures should not issue warning when below all thresholds."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        sensors={"readings": [
            {"label": "CPU Temp", "current_c": 50, "high_c": 80, "critical_c": 95},
        ]},
    )
    issues = analyze(snapshot)
    assert not any("temperature" in i.title.lower() for i in issues)


def test_analyze_memory_with_processes() -> None:
    """_check_memory should include top RAM processes when available."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        memory={
            "total_mb": 32768,
            "available_mb": 512,
            "processes": [
                {"name": "python.exe", "memory_mb": 1024},
                {"name": "chrome.exe", "memory_mb": 2048},
                {"name": "system.exe", "memory_mb": 512},
            ],
        },
    )
    issues = analyze(snapshot)
    assert any(i.title == "Insufficient available memory" for i in issues)
    causes = issues[0].causes
    assert any("python.exe" in c for c in causes)
    assert any("chrome.exe" in c for c in causes)


def test_analyze_memory_no_processes() -> None:
    """_check_memory should work when no process data is available."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        memory={
            "total_mb": 32768,
            "available_mb": 512,
        },
    )
    issues = analyze(snapshot)
    assert any(i.title == "Insufficient available memory" for i in issues)


def test_analyze_no_memory_data() -> None:
    """_check_memory should return early when memory data is missing."""
    snapshot = SystemSnapshot(collected_at="2024-01-01T00:00:00")
    issues = analyze(snapshot)
    assert not any(i.title == "Insufficient available memory" for i in issues)


def test_analyze_disk_health_smart() -> None:
    """_check_disk_health should check SMART health."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        system={"smart": {
            "available": True,
            "health_issues": [
                {"friendly_name": "Disk 0", "health_status": "warning", "device_id": "0"},
            ],
        }},
    )
    issues = analyze(snapshot)
    assert any("Disk health warning" in i.title for i in issues)


def test_analyze_disk_reliability_errors() -> None:
    """_check_disk_health should check reliability counters."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        system={"smart": {
            "available": True,
            "reliability_counters": [
                {"device_id": "0", "read_errors_total": 150, "write_errors_total": 50, "temperature_c": 55},
            ],
        }},
    )
    issues = analyze(snapshot)
    assert any("Disk I/O errors" in i.title for i in issues)
    assert any("Disk temperature high" in i.title for i in issues)


def test_analyze_disk_no_errors() -> None:
    """_check_disk_health should not trigger when no errors."""
    snapshot = SystemSnapshot(
        collected_at="2024-01-01T00:00:00",
        system={"smart": {
            "available": True,
            "reliability_counters": [
                {"device_id": "0", "read_errors_total": 5, "write_errors_total": 5, "temperature_c": 40},
            ],
        }},
    )
    issues = analyze(snapshot)
    assert not any("Disk I/O errors" in i.title for i in issues)
    assert not any("Disk temperature high" in i.title for i in issues)