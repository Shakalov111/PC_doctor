from pcdoctor.analysis.models import SystemSnapshot
from pcdoctor.analysis.rules import analyze


def test_detects_disk_almost_full():
    snapshot = SystemSnapshot(
        collected_at="2026-01-01T00:00:00+00:00",
        disks=[{
            "mountpoint": "C:\\",
            "used_percent": 96.0,
            "free_gb": 8.0,
        }],
    )
    issues = analyze(snapshot)
    assert any("Low free disk space" in issue.title for issue in issues)


def test_detects_low_memory_with_swap():
    snapshot = SystemSnapshot(
        collected_at="2026-01-01T00:00:00+00:00",
        memory={
            "total_mb": 16000,
            "available_mb": 500,
            "swap_percent": 25,
        },
    )
    issues = analyze(snapshot)
    assert any(issue.title == "Insufficient available memory" for issue in issues)


def test_no_issues_for_healthy_snapshot():
    snapshot = SystemSnapshot(
        collected_at="2026-01-01T00:00:00+00:00",
        cpu={"usage_percent": 15},
        memory={"total_mb": 16000, "available_mb": 8000, "swap_percent": 0},
        disks=[{"mountpoint": "C:\\", "used_percent": 50, "free_gb": 100}],
        sensors={"readings": []},
        events={"groups": []},
    )
    assert analyze(snapshot) == []


def test_detects_disk_health_warning():
    snapshot = SystemSnapshot(
        collected_at="2026-01-01T00:00:00+00:00",
        system={
            "smart": {
                "available": True,
                "health_issues": [
                    {
                        "device_id": "\\\\.\\PHYSICALDRIVE0",
                        "friendly_name": "Samsung SSD 970",
                        "health_status": "Unhealthy",
                        "operational_status": "Failing",
                    }
                ],
                "reliability_counters": [],
            }
        },
    )
    issues = analyze(snapshot)
    assert any("Disk health warning" in issue.title for issue in issues)
    assert any(issue.fix_id == "run_disk_check" for issue in issues)


def test_detects_disk_io_errors():
    snapshot = SystemSnapshot(
        collected_at="2026-01-01T00:00:00+00:00",
        system={
            "smart": {
                "available": True,
                "health_issues": [],
                "reliability_counters": [
                    {
                        "device_id": "\\\\.\\PHYSICALDRIVE0",
                        "read_errors_total": 250,
                        "write_errors_total": 10,
                        "temperature_c": 45,
                    }
                ],
            }
        },
    )
    issues = analyze(snapshot)
    assert any("Disk I/O errors" in issue.title for issue in issues)


def test_detects_disk_high_temperature():
    snapshot = SystemSnapshot(
        collected_at="2026-01-01T00:00:00+00:00",
        system={
            "smart": {
                "available": True,
                "health_issues": [],
                "reliability_counters": [
                    {
                        "device_id": "\\\\.\\PHYSICALDRIVE0",
                        "read_errors_total": 0,
                        "write_errors_total": 0,
                        "temperature_c": 65,
                    }
                ],
            }
        },
    )
    issues = analyze(snapshot)
    assert any("Disk temperature high" in issue.title for issue in issues)


def test_smart_unavailable_no_issues():
    snapshot = SystemSnapshot(
        collected_at="2026-01-01T00:00:00+00:00",
        system={"smart": {"available": False}},
    )
    issues = analyze(snapshot)
    assert not any("Disk" in issue.title for issue in issues)
