"""Tests for pcdoctor.fixes.executor module."""

from unittest.mock import MagicMock, patch

import pytest

from pcdoctor.config import AppConfig
from pcdoctor.fixes.executor import FixExecutor


class TestFixExecutor:
    def test_executor_init(self) -> None:
        config = AppConfig()
        executor = FixExecutor(config)
        assert executor.config is config

    def test_execute_unknown_fix(self) -> None:
        config = AppConfig()
        executor = FixExecutor(config)
        record = executor.execute("nonexistent_fix")
        assert record.success is False
        assert "not in whitelist" in record.error

    def test_execute_disabled_fix(self) -> None:
        config = AppConfig()
        executor = FixExecutor(config)
        with patch("pcdoctor.fixes.executor.get_fix") as mock_get:
            from pcdoctor.fixes.registry import FixEntry
            mock_get.return_value = FixEntry(
                fix_id="disabled_fix", title="Disabled", description="desc",
                risk="low", run="pcdoctor.fixes.actions.clean_temp_files", enabled=False
            )
            record = executor.execute("disabled_fix")
        assert record.success is False
        assert "disabled" in record.error

    def test_user_declines(self) -> None:
        config = AppConfig()
        executor = FixExecutor(config)
        with patch("builtins.input", return_value="n"):
            record = executor.execute("clean_temp_files")
        assert record.success is False
        assert "declined" in record.error

    def test_dry_run(self) -> None:
        config = AppConfig(dry_run=True)
        executor = FixExecutor(config)
        record = executor.execute("clean_temp_files")
        assert record.success is True
        assert "dry-run" in record.result

    def test_auto_confirm_low_risk(self) -> None:
        config = AppConfig(auto_execute_low_risk=True)
        executor = FixExecutor(config)
        with patch("pcdoctor.fixes.executor.FIX_FUNCTIONS") as mock_funcs:
            mock_funcs.get.return_value = lambda: (True, "Done", False)
            record = executor.execute("clean_temp_files")
        assert record.success is True

    def test_execute_success(self) -> None:
        config = AppConfig()
        executor = FixExecutor(config)
        with patch("builtins.input", return_value="y"), patch(
            "pcdoctor.fixes.executor.FIX_FUNCTIONS"
        ) as mock_funcs:
            mock_funcs.get.return_value = lambda: (True, "Done", False)
            record = executor.execute("clean_temp_files")
        assert record.success is True
        assert record.result == "Done"

