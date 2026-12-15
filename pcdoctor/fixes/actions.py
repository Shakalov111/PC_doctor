"""Fix implementations -- the actual actions PCDoctor can execute.

Each function returns a tuple ``(success: bool, result: str, undo_available: bool)``.
Actions that need administrator rights check for those rights first and
report clearly if they are missing. All functions are read-safe by default;
destructive operations are limited to the whitelisted catalog.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
from typing import Any

import psutil


def _is_admin() -> bool:
    """Return True if the current process has administrator rights."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except OSError:
        return False


def _require_admin() -> tuple[bool, str, bool]:
    """Return (False, message, False) if not running as admin."""
    if not _is_admin():
        return (
            False,
            "Administrator rights are required for this action. Please run PCDoctor as administrator.",
            False,
        )
    return (True, "", False)


# ---------------------------------------------------------------------------
# Low-risk fixes
# ---------------------------------------------------------------------------

def clean_temp_files() -> tuple[bool, str, bool]:
    """Clear temporary files from %TEMP% and C:\\Windows\\Temp."""
    cleaned = 0
    errors: list[str] = []
    temp_dirs = [os.environ.get("TEMP", ""), os.environ.get("TMP", ""), r"C:\Windows\Temp"]
    for temp_dir in temp_dirs:
        if not temp_dir or not os.path.isdir(temp_dir):
            continue
        for entry in os.listdir(temp_dir):
            path = os.path.join(temp_dir, entry)
            try:
                if os.path.isdir(path) and not os.path.islink(path):
                    shutil.rmtree(path, ignore_errors=True)
                else:
                    os.remove(path)
                cleaned += 1
            except (OSError, PermissionError) as exc:
                errors.append(f"{path}: {exc}")
    msg = f"Cleaned {cleaned} temporary items."
    if errors:
        msg += f" {len(errors)} items could not be removed: {'; '.join(errors[:3])}"
    return (True, msg, False)


def flush_dns() -> tuple[bool, str, bool]:
    """Flush the DNS resolver cache."""
    try:
        result = subprocess.run(
            ["ipconfig", "/flushdns"],
            capture_output=True, text=True, timeout=15, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode == 0:
            return (True, "DNS resolver cache flushed successfully.", False)
        return (False, f"ipconfig /flushdns failed: {result.stderr.strip()}", False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return (False, f"Failed to flush DNS: {exc}", False)


# ---------------------------------------------------------------------------
# Medium-risk fixes
# ---------------------------------------------------------------------------

def restart_service(service_name: str = "") -> tuple[bool, str, bool]:
    """Restart a Windows service by name. Requires administrator rights."""
    ok, msg, _ = _require_admin()
    if not ok:
        return (False, msg, False)
    if not service_name:
        return (False, "No service name specified.", False)
    try:
        stop = subprocess.run(
            ["sc", "stop", service_name],
            capture_output=True, text=True, timeout=15, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        start = subprocess.run(
            ["sc", "start", service_name],
            capture_output=True, text=True, timeout=15, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if start.returncode == 0:
            return (True, f"Service '{service_name}' restarted.", True)
        return (False, f"Failed to restart '{service_name}': {start.stderr.strip()}", False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return (False, f"Failed to restart service: {exc}", False)


def disable_startup_item(item_name: str = "") -> tuple[bool, str, bool]:
    """Disable a startup item via the Run registry key. Requires administrator rights."""
    ok, msg, _ = _require_admin()
    if not ok:
        return (False, msg, False)
    if not item_name:
        return (False, "No startup item name specified.", False)
    try:
        import winreg  # type: ignore
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_ALL_ACCESS) as key:
                winreg.DeleteValue(key, item_name)
            return (True, f"Startup item '{item_name}' disabled.", True)
        except FileNotFoundError:
            return (False, f"Startup item '{item_name}' not found in registry.", False)
    except (OSError, PermissionError, ImportError) as exc:
        return (False, f"Failed to disable startup item: {exc}", False)


def clear_update_cache() -> tuple[bool, str, bool]:
    """Clear the Windows Update cache. Requires administrator rights."""
    ok, msg, _ = _require_admin()
    if not ok:
        return (False, msg, False)
    try:
        subprocess.run(
            ["net", "stop", "wuauserv"],
            capture_output=True, text=True, timeout=30, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        cache_dir = r"C:\Windows\SoftwareDistribution\Download"
        removed = 0
        if os.path.isdir(cache_dir):
            for entry in os.listdir(cache_dir):
                path = os.path.join(cache_dir, entry)
                try:
                    if os.path.isdir(path):
                        shutil.rmtree(path, ignore_errors=True)
                    else:
                        os.remove(path)
                    removed += 1
                except OSError:
                    pass
        subprocess.run(
            ["net", "start", "wuauserv"],
            capture_output=True, text=True, timeout=30, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return (True, f"Cleared {removed} items from Windows Update cache.", False)
    except (OSError, PermissionError) as exc:
        return (False, f"Failed to clear update cache: {exc}", False)


def run_disk_check(drive: str = "C:") -> tuple[bool, str, bool]:
    """Schedule a disk check on the given drive. Requires administrator rights."""
    ok, msg, _ = _require_admin()
    if not ok:
        return (False, msg, False)
    try:
        result = subprocess.run(
            ["chkdsk", drive, "/f"],
            capture_output=True, text=True, timeout=30, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode == 0:
            return (True, f"Disk check scheduled on {drive}.", False)
        return (False, f"chkdsk failed: {result.stderr.strip()}", False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return (False, f"Failed to run disk check: {exc}", False)


def kill_process(pid: int = 0) -> tuple[bool, str, bool]:
    """Terminate a process by PID. Requires administrator rights for system processes."""
    if not pid:
        return (False, "No PID specified.", False)
    try:
        proc = psutil.Process(pid)
        name = proc.name()
        proc.terminate()
        proc.wait(timeout=10)
        return (True, f"Process '{name}' (PID {pid}) terminated.", False)
    except psutil.NoSuchProcess:
        return (False, f"Process with PID {pid} not found.", False)
    except psutil.AccessDenied:
        return (False, f"Access denied terminating PID {pid}; administrator rights may be required.", False)
    except psutil.TimeoutExpired:
        try:
            psutil.Process(pid).kill()
            return (True, f"Process PID {pid} killed after timeout.", False)
        except psutil.Error as exc:
            return (False, f"Failed to kill process: {exc}", False)
    except psutil.Error as exc:
        return (False, f"Failed to terminate process: {exc}", False)