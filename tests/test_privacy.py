"""Tests for pcdoctor.privacy module."""

import pytest

from pcdoctor.privacy import compress_snapshot, mask_dict, mask_text, prepare_for_cloud


class TestMaskText:
    def test_masks_email(self) -> None:
        result = mask_text("Contact admin@example.com for help")
        assert "<EMAIL>" in result
        assert "admin@example.com" not in result

    def test_masks_ip_address(self) -> None:
        result = mask_text("Server at 192.168.1.100 is down")
        assert "<IP>" in result
        assert "192.168.1.100" not in result

    def test_masks_mac_address(self) -> None:
        result = mask_text("MAC: 00-1A-2B-3C-4D-5E")
        assert "<MAC>" in result

    def test_no_pii_unchanged(self) -> None:
        result = mask_text("Just a regular sentence here.")
        assert result == "Just a regular sentence here."

    def test_empty_string(self) -> None:
        assert mask_text("") == ""


class TestMaskDict:
    def test_masks_nested_strings(self) -> None:
        data = {"user": "john.doe@company.com", "nested": {"ip": "10.0.0.1"}}
        result = mask_dict(data)
        assert result["user"] == "<EMAIL>"
        assert result["nested"]["ip"] == "<IP>"

    def test_preserves_non_strings(self) -> None:
        data = {"count": 42, "ratio": 3.14, "flag": True}
        result = mask_dict(data)
        assert result["count"] == 42
        assert result["ratio"] == 3.14
        assert result["flag"] is True

    def test_masks_list_of_strings(self) -> None:
        data = {"ips": ["1.2.3.4", "5.6.7.8"]}
        result = mask_dict(data)
        assert result["ips"] == ["<IP>", "<IP>"]


class TestCompressSnapshot:
    def test_returns_compact_dict(self) -> None:
        snapshot = {
            "platform": {"python_implementation": "CPython", "python_version": "3.11"},
            "cpu": {"usage_percent": 50, "logical_cores": 8},
            "memory": {
                "total_mb": 16000,
                "available_mb": 8000,
                "used_percent": 50,
                "swap_percent": 10,
                "top_processes": [{"pid": 1, "name": "app", "memory_mb": 100}],
            },
            "disks": [
                {"mountpoint": "C:\\", "used_percent": 95, "free_gb": 5, "filesystem": "NTFS"},
                {"mountpoint": "D:\\", "used_percent": 30, "free_gb": 200, "filesystem": "NTFS"},
            ],
        }
        result = compress_snapshot(snapshot)
        assert "platform" in result
        assert "cpu" in result
        assert "memory" in result
        assert "disks" in result
        # Only disks above 80% should be kept
        assert len(result["disks"]) == 1
        assert result["disks"][0]["mountpoint"] == "C:\\"

    def test_limits_top_processes(self) -> None:
        snapshot = {
            "memory": {
                "total_mb": 16000,
                "available_mb": 8000,
                "used_percent": 50,
                "swap_percent": 10,
                "top_processes": [{"pid": i, "name": f"proc{i}", "memory_mb": i * 10} for i in range(20)],
            },
        }
        result = compress_snapshot(snapshot)
        assert len(result["memory"]["top_processes"]) == 10

    def test_empty_snapshot(self) -> None:
        result = compress_snapshot({})
        assert result == {}


class TestPrepareForCloud:
    def test_compresses_and_masks(self) -> None:
        snapshot = {
            "platform": {"python_implementation": "CPython"},
            "cpu": {"usage_percent": 50, "logical_cores": 8},
            "disks": [
                {"mountpoint": "C:\\", "used_percent": 95, "free_gb": 5},
            ],
        }
        result = prepare_for_cloud(snapshot)
        assert "platform" in result
        assert result["platform"]["python_implementation"] == "CPython"
