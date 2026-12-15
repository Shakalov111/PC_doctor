"""Fix catalog: safe, pre-written remediation actions."""

from pcdoctor.fixes.registry import FIX_CATALOG, get_fix, list_fixes
from pcdoctor.fixes.actions import (
    clean_temp_files,
    flush_dns,
    restart_service,
    disable_startup_item,
    clear_update_cache,
    run_disk_check,
    kill_process,
)

__all__ = [
    "FIX_CATALOG",
    "get_fix",
    "list_fixes",
    "clean_temp_files",
    "flush_dns",
    "restart_service",
    "disable_startup_item",
    "clear_update_cache",
    "run_disk_check",
    "kill_process",
]