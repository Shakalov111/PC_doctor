"""Tests for pcdoctor.fixes.registry module."""

from pcdoctor.fixes.registry import FIX_CATALOG, FixEntry, get_fix, is_valid_fix_id, list_fixes


class TestFixCatalog:
    def test_catalog_has_expected_fixes(self) -> None:
        expected = {
            "clean_temp_files",
            "flush_dns",
            "restart_service",
            "disable_startup_item",
            "clear_update_cache",
            "run_disk_check",
            "kill_process",
        }
        assert set(FIX_CATALOG.keys()) == expected

    def test_fix_entries_have_metadata(self) -> None:
        fix = FIX_CATALOG["clean_temp_files"]
        assert fix.fix_id == "clean_temp_files"
        assert fix.risk == "low"
        assert fix.enabled is True
        assert fix.undo is None

    def test_medium_risk_has_undo(self) -> None:
        fix = FIX_CATALOG["restart_service"]
        assert fix.risk == "medium"
        assert fix.undo is not None


class TestGetFix:
    def test_get_existing_fix(self) -> None:
        fix = get_fix("clean_temp_files")
        assert fix is not None
        assert fix.fix_id == "clean_temp_files"

    def test_get_nonexistent_fix(self) -> None:
        assert get_fix("nonexistent_fix") is None


class TestListFixes:
    def test_list_all(self) -> None:
        fixes = list_fixes(enabled_only=False)
        assert len(fixes) == len(FIX_CATALOG)

    def test_list_enabled_only(self) -> None:
        fixes = list_fixes(enabled_only=True)
        assert all(f.enabled for f in fixes)


class TestIsValidFixId:
    def test_valid_ids(self) -> None:
        assert is_valid_fix_id("clean_temp_files") is True
        assert is_valid_fix_id("run_disk_check") is True

    def test_invalid_ids(self) -> None:
        assert is_valid_fix_id("format_disk") is False
        assert is_valid_fix_id("delete_system32") is False
        assert is_valid_fix_id("") is False