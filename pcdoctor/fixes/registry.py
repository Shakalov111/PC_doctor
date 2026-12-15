"""Fix catalog (whitelist).

These are the only actions PCDoctor is able to run. Each fix has metadata
(title, description, risk level, and optional undo reference). The catalog
is intentionally small and auditable -- the AI can only return ``fix_id``
values that exist here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FixEntry:
    fix_id: str
    title: str
    description: str
    risk: str  # "low", "medium", "high"
    run: str  # fully qualified function reference, e.g. "pcdoctor.fixes.actions.clean_temp_files"
    undo: str | None = None
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "fix_id": self.fix_id,
            "title": self.title,
            "description": self.description,
            "risk": self.risk,
            "run": self.run,
            "undo": self.undo,
            "enabled": self.enabled,
        }


# The whitelist of safe fixes. Order is meaningful for display.
FIX_CATALOG: dict[str, FixEntry] = {
    "clean_temp_files": FixEntry(
        fix_id="clean_temp_files",
        title="Clear temporary files",
        description="Delete old files in %TEMP% and C:\\Windows\\Temp to free disk space.",
        risk="low",
        run="pcdoctor.fixes.actions.clean_temp_files",
        undo=None,
        enabled=True,
    ),
    "flush_dns": FixEntry(
        fix_id="flush_dns",
        title="Reset DNS cache",
        description="Flush the DNS resolver cache using ipconfig /flushdns.",
        risk="low",
        run="pcdoctor.fixes.actions.flush_dns",
        undo=None,
        enabled=True,
    ),
    "restart_service": FixEntry(
        fix_id="restart_service",
        title="Restart a Windows service",
        description="Restart a service from the allowed list using sc or win32serviceutil.",
        risk="medium",
        run="pcdoctor.fixes.actions.restart_service",
        undo="pcdoctor.fixes.actions.restart_service",
        enabled=True,
    ),
    "disable_startup_item": FixEntry(
        fix_id="disable_startup_item",
        title="Disable a startup item",
        description="Disable a startup item via Run registry keys; the original value is saved for undo.",
        risk="medium",
        run="pcdoctor.fixes.actions.disable_startup_item",
        undo="pcdoctor.fixes.actions.disable_startup_item",
        enabled=True,
    ),
    "clear_update_cache": FixEntry(
        fix_id="clear_update_cache",
        title="Clear Windows Update cache",
        description="Stop wuauserv, clear SoftwareDistribution\\Download, restart the service.",
        risk="medium",
        run="pcdoctor.fixes.actions.clear_update_cache",
        undo=None,
        enabled=True,
    ),
    "run_disk_check": FixEntry(
        fix_id="run_disk_check",
        title="Schedule a disk check",
        description="Run chkdsk to check and repair file system errors.",
        risk="medium",
        run="pcdoctor.fixes.actions.run_disk_check",
        undo=None,
        enabled=True,
    ),
    "kill_process": FixEntry(
        fix_id="kill_process",
        title="Terminate a hung process",
        description="Terminate a process by PID using psutil.",
        risk="medium",
        run="pcdoctor.fixes.actions.kill_process",
        undo=None,
        enabled=True,
    ),
}


def get_fix(fix_id: str) -> FixEntry | None:
    """Return a fix entry by id, or None if not in the catalog."""
    return FIX_CATALOG.get(fix_id)


def list_fixes(enabled_only: bool = True) -> list[FixEntry]:
    """Return all (or enabled-only) fix entries."""
    fixes = list(FIX_CATALOG.values())
    if enabled_only:
        fixes = [f for f in fixes if f.enabled]
    return fixes


def is_valid_fix_id(fix_id: str) -> bool:
    """Return True if fix_id exists in the whitelist."""
    return fix_id in FIX_CATALOG