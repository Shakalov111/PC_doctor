"""Tests for pcdoctor.storage module using a temporary database path."""

import os
import tempfile
from datetime import datetime, timezone

import pytest

from pcdoctor.analysis.models import ActionRecord, Issue, SystemSnapshot
from pcdoctor.storage import get_connection, get_recent_actions, get_recent_diagnostics, save_action, save_diagnostic


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch) -> str:
    """Redirect storage to a temporary database file."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setenv("APPDATA", os.path.dirname(path))
    import pcdoctor.storage as storage_module
    monkeypatch.setattr(storage_module, "_get_db_path", lambda: __import__("pathlib").Path(path))
    yield path
    os.unlink(path)


class TestSaveDiagnostic:
    def test_save_and_retrieve(self, temp_db: str) -> None:
        snapshot = SystemSnapshot(
            collected_at="2026-01-01T00:00:00+00:00",
            platform={"python_implementation": "CPython"},
        )
        issues = [Issue(title="Test issue", severity="high", confidence=0.9, source="rules")]
        row_id = save_diagnostic(snapshot, issues)
        assert row_id > 0

        diagnostics = get_recent_diagnostics(limit=5)
        assert len(diagnostics) == 1
        assert diagnostics[0]["collected_at"] == "2026-01-01T00:00:00+00:00"


class TestSaveAction:
    def test_save_and_retrieve(self, temp_db: str) -> None:
        record = ActionRecord(
            timestamp="2026-01-01T00:00:00+00:00",
            action="clean_temp_files",
            success=True,
            result="Cleaned 10 items",
            undo_available=False,
        )
        row_id = save_action(record)
        assert row_id > 0

        actions = get_recent_actions(limit=5)
        assert len(actions) == 1
        assert actions[0]["action"] == "clean_temp_files"
        assert actions[0]["success"] == 1

    def test_failed_action(self, temp_db: str) -> None:
        record = ActionRecord(
            timestamp="2026-01-01T00:00:00+00:00",
            action="run_disk_check",
            success=False,
            error="Access denied",
            undo_available=False,
        )
        save_action(record)
        actions = get_recent_actions(limit=5)
        assert actions[0]["success"] == 0
        assert actions[0]["error"] == "Access denied"
