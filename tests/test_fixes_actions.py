"""Tests for pcdoctor.fixes.actions module."""

import subprocess
from unittest.mock import MagicMock, patch

import pytest

from pcdoctor.fixes.actions import (
    clear_update_cache,
    clean_temp_files,
    disable_startup_item,
    flush_dns,
    kill_process,
    restart_service,
    run_disk_check,
)


class TestCleanTempFiles:
    @patch("pcdoctor.fixes.actions.os.listdir", return_value=[])
    @patch("pcdoctor.fixes.actions.os.path.isdir", return_value=True)
    @patch("pcdoctor.fixes.actions.os.environ.get", side_effect=lambda k, d="": "C:\\Temp" if k == "TEMP" else d)
    def test_returns_tuple(
        self, mock_env: MagicMock, mock_isdir: MagicMock, mock_listdir: MagicMock
    ) -> None:
        result = clean_temp_files()
        assert isinstance(result, tuple)
        assert len(result) == 3
        assert isinstance(result[0], bool)
        assert isinstance(result[1], str)
        assert isinstance(result[2], bool)

    @patch("pcdoctor.fixes.actions.os.path.isdir", return_value=False)
    @patch("pcdoctor.fixes.actions.os.environ.get", return_value="")
    def test_no_temp_dirs(self, mock_env: MagicMock, mock_isdir: MagicMock) -> None:
        success, msg, undo = clean_temp_files()
        assert success is True
        assert "Cleaned 0 temporary items" in msg

    @patch("pcdoctor.fixes.actions.os.listdir", return_value=[])
    @patch("pcdoctor.fixes.actions.os.path.isdir", return_value=True)
    @patch("pcdoctor.fixes.actions.os.environ.get", side_effect=lambda k, d="": "C:\\Temp" if k == "TEMP" else d)
    def test_clean_temp_files_mocked(
        self, mock_env: MagicMock, mock_isdir: MagicMock, mock_listdir: MagicMock
    ) -> None:
        success, msg, undo = clean_temp_files()
        assert success is True
        mock_listdir.assert_called()


class TestFlushDns:
    @patch("pcdoctor.fixes.actions.subprocess.run")
    def test_success(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=0, stderr="")
        success, msg, undo = flush_dns()
        assert success is True
        assert undo is False

    @patch("pcdoctor.fixes.actions.subprocess.run")
    def test_failure(self, mock_run: MagicMock) -> None:
        mock_run.return_value = MagicMock(returncode=1, stderr="Access denied")
        success, msg, undo = flush_dns()
        assert success is False


class TestRestartService:
    @patch("pcdoctor.fixes.actions._is_admin", return_value=False)
    def test_requires_admin(self, mock_admin: MagicMock) -> None:
        success, msg, undo = restart_service("spooler")
        assert success is False
        assert "Administrator" in msg


class TestKillProcess:
    def test_no_pid(self) -> None:
        success, msg, undo = kill_process(0)
        assert success is False

    @patch("pcdoctor.fixes.actions.psutil.Process")
    def test_kill_existing_process(self, mock_process: MagicMock) -> None:
        mock_proc = MagicMock()
        mock_proc.name.return_value = "test.exe"
        mock_process.return_value = mock_proc
        success, msg, undo = kill_process(1234)
        assert success is True
        mock_proc.terminate.assert_called_once()

    @patch("pcdoctor.fixes.actions.psutil.Process")
    def test_process_not_found(self, mock_process: MagicMock) -> None:
        import psutil
        mock_process.side_effect = psutil.NoSuchProcess(1234)
        success, msg, undo = kill_process(1234)
        assert success is False


class TestRunDiskCheck:
    @patch("pcdoctor.fixes.actions._is_admin", return_value=False)
    def test_requires_admin(self, mock_admin: MagicMock) -> None:
        success, msg, undo = run_disk_check("C:")
        assert success is False


class TestClearUpdateCache:
    @patch("pcdoctor.fixes.actions._is_admin", return_value=False)
    def test_requires_admin(self, mock_admin: MagicMock) -> None:
        success, msg, undo = clear_update_cache()
        assert success is False


class TestDisableStartupItem:
    @patch("pcdoctor.fixes.actions._is_admin", return_value=False)
    def test_requires_admin(self, mock_admin: MagicMock) -> None:
        success, msg, undo = disable_startup_item("SomeApp")
        assert success is False