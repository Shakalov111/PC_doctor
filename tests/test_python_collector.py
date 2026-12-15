"""Tests for pcdoctor.collectors.python.PythonCollector and its integration."""

from pcdoctor.collectors.python import PythonCollector
from pcdoctor.main import collect_snapshot


def test_python_collector_name() -> None:
    assert PythonCollector.name == "platform"


def test_python_collector_returns_dict() -> None:
    result = PythonCollector().collect()
    assert isinstance(result, dict)


def test_python_collector_contains_required_keys() -> None:
    result = PythonCollector().collect()
    required = {
        "python_version",
        "python_implementation",
        "python_executable",
        "operating_system_platform",
    }
    assert required.issubset(result.keys())


def test_collect_snapshot_includes_platform() -> None:
    snapshot = collect_snapshot(include_logs=False)
    assert snapshot.platform["python_version"]
    assert snapshot.platform["python_implementation"]
    assert snapshot.platform["python_executable"]
    assert snapshot.platform["operating_system_platform"]
    assert "platform" not in snapshot.collector_errors
