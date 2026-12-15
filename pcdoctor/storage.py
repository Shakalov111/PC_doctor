"""Local SQLite storage for diagnostic history and action logs.

Diagnostic history and executed actions are stored in a local SQLite
database under ``%APPDATA%\\PCDoctor``. This enables before/after
comparisons and trend tracking (rising temperatures, error counts, etc.)
without needing internet access or external services.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pcdoctor.analysis.models import ActionRecord, Fix, Issue, SystemSnapshot


def _get_db_path() -> Path:
    """Resolve the database path from the APPDATA environment variable."""
    import os

    appdata = os.environ.get("APPDATA", str(Path.home()))
    data_dir = Path(appdata) / "PCDoctor"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "pcdoctor.db"


def get_connection() -> sqlite3.Connection:
    """Open (and initialize) the SQLite database connection."""
    db_path = _get_db_path()
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    _init_schema(conn)
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    """Create tables if they do not exist."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS diagnostics (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            collected_at  TEXT NOT NULL,
            snapshot_json TEXT NOT NULL,
            issues_json   TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS actions (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp     TEXT NOT NULL,
            action        TEXT NOT NULL,
            success       INTEGER NOT NULL,
            result        TEXT DEFAULT '',
            error         TEXT,
            undo_available INTEGER DEFAULT 0
        );

        CREATE INDEX IF NOT EXISTS idx_diagnostics_collected_at
            ON diagnostics(collected_at);
        CREATE INDEX IF NOT EXISTS idx_actions_timestamp
            ON actions(timestamp);
        """
    )
    conn.commit()


def save_diagnostic(snapshot: SystemSnapshot, issues: list[Issue]) -> int:
    """Persist a diagnostic run and return its row id."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO diagnostics (collected_at, snapshot_json, issues_json) "
            "VALUES (?, ?, ?)",
            (
                snapshot.collected_at,
                json.dumps(snapshot.to_dict(), ensure_ascii=False),
                json.dumps([i.to_dict() for i in issues], ensure_ascii=False),
            ),
        )
        conn.commit()
        return cur.lastrowid or 0
    finally:
        conn.close()


def get_recent_diagnostics(limit: int = 10) -> list[dict[str, Any]]:
    """Return the most recent diagnostic runs."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id, collected_at, snapshot_json, issues_json "
            "FROM diagnostics ORDER BY collected_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def save_action(record: ActionRecord) -> int:
    """Persist an executed action and return its row id."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO actions (timestamp, action, success, result, error, undo_available) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                record.timestamp,
                record.action,
                int(record.success),
                record.result,
                record.error,
                int(record.undo_available),
            ),
        )
        conn.commit()
        return cur.lastrowid or 0
    finally:
        conn.close()


def get_recent_actions(limit: int = 20) -> list[dict[str, Any]]:
    """Return the most recent action log entries."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT timestamp, action, success, result, error, undo_available "
            "FROM actions ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()