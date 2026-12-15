"""Fix executor -- the single point through which fixes are run.

The executor handles user confirmation, dry-run mode, execution, and
action logging. It is the only component that can invoke fix actions,
ensuring no fix runs without proper validation and user consent.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from pcdoctor.analysis.models import ActionRecord
from pcdoctor.config import AppConfig
from pcdoctor.fixes.actions import (
    clear_update_cache,
    clean_temp_files,
    disable_startup_item,
    flush_dns,
    kill_process,
    restart_service,
    run_disk_check,
)
from pcdoctor.fixes.registry import FIX_CATALOG, FixEntry, get_fix, is_valid_fix_id
from pcdoctor.storage import save_action

# Map fix_id -> callable function. This is the dispatch table.
FIX_FUNCTIONS: dict[str, Callable[..., tuple[bool, str, bool]]] = {
    "clean_temp_files": clean_temp_files,
    "flush_dns": flush_dns,
    "restart_service": restart_service,
    "disable_startup_item": disable_startup_item,
    "clear_update_cache": clear_update_cache,
    "run_disk_check": run_disk_check,
    "kill_process": kill_process,
}


class FixExecutor:
    """Executes fix actions with confirmation, dry-run, and logging."""

    def __init__(self, config: AppConfig, auto_confirm: bool = False) -> None:
        self.config = config
        self.auto_confirm = auto_confirm  # True for non-interactive / CI use

    def confirm(self, fix: FixEntry) -> bool:
        """Ask the user to confirm a fix. Returns True if confirmed."""
        if self.config.dry_run:
            print(f"[dry-run] Would execute: {fix.title} ({fix.fix_id})")
            return True
        if self.auto_confirm:
            return True
        if fix.risk == "low" and self.config.auto_execute_low_risk:
            return True
        prompt = (
            f"\nFix: {fix.title}\n"
            f"  Risk: {fix.risk}\n"
            f"  Description: {fix.description}\n"
            f"  Fix ID: {fix.fix_id}\n"
            f"Run this fix? [y/N]: "
        )
        try:
            response = input(prompt).strip().lower()
        except EOFError:
            return False
        return response in ("y", "yes")

    def execute(self, fix_id: str, **kwargs: Any) -> ActionRecord:
        """Execute a fix by id. Returns an ActionRecord.

        If fix_id is not in the whitelist, returns a failed ActionRecord.
        """
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

        if not is_valid_fix_id(fix_id):
            record = ActionRecord(
                timestamp=timestamp,
                action=fix_id,
                success=False,
                error=f"Unknown fix_id '{fix_id}' not in whitelist",
                undo_available=False,
            )
            save_action(record)
            return record

        fix = get_fix(fix_id)
        assert fix is not None  # is_valid_fix_id guarantees this

        if not fix.enabled:
            record = ActionRecord(
                timestamp=timestamp,
                action=fix_id,
                success=False,
                error=f"Fix '{fix_id}' is disabled",
                undo_available=False,
            )
            save_action(record)
            return record

        if not self.confirm(fix):
            record = ActionRecord(
                timestamp=timestamp,
                action=fix_id,
                success=False,
                error="User declined confirmation",
                undo_available=False,
            )
            save_action(record)
            return record

        if self.config.dry_run:
            record = ActionRecord(
                timestamp=timestamp,
                action=fix_id,
                success=True,
                result=f"[dry-run] Would execute: {fix.title}",
                undo_available=False,
            )
            save_action(record)
            return record

        func = FIX_FUNCTIONS.get(fix_id)
        if func is None:
            record = ActionRecord(
                timestamp=timestamp,
                action=fix_id,
                success=False,
                error=f"No implementation for fix_id '{fix_id}'",
                undo_available=False,
            )
            save_action(record)
            return record

        try:
            success, result, undo_available = func(**kwargs)
        except Exception as exc:  # Handle execution errors gracefully
            record = ActionRecord(
                timestamp=timestamp,
                action=fix_id,
                success=False,
                error=f"{type(exc).__name__}: {exc}",
                undo_available=False,
            )
            save_action(record)
            return record

        record = ActionRecord(
            timestamp=timestamp,
            action=fix_id,
            success=success,
            result=result,
            error=None if success else result,
            undo_available=undo_available,
        )
        save_action(record)
        return record

    def execute_with_params(self, fix_id: str, params: dict[str, Any]) -> ActionRecord:
        """Execute a fix with named parameters extracted from kwargs."""
        return self.execute(fix_id, **params)
