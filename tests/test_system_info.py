"""Tests for utils.system_info.get_python_info."""

import platform
import sys

from utils.system_info import get_python_info


def test_get_python_info_returns_dict() -> None:
    result = get_python_info()
    assert isinstance(result, dict)


def test_get_python_info_contains_required_keys() -> None:
    result = get_python_info()
    required_keys = {
        "python_version",
        "python_implementation",
        "python_executable",
        "operating_system_platform",
    }
    assert required_keys.issubset(result.keys())


def test_get_python_info_values_match_stdlib() -> None:
    result = get_python_info()
    assert result["python_version"] == sys.version
    assert result["python_implementation"] == platform.python_implementation()
    assert result["python_executable"] == sys.executable
    assert result["operating_system_platform"] == platform.platform()


def test_get_python_info_values_are_strings() -> None:
    result = get_python_info()
    for key in (
        "python_version",
        "python_implementation",
        "python_executable",
        "operating_system_platform",
    ):
        assert isinstance(result[key], str)
