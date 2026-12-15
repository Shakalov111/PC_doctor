"""Tests for pcdoctor.report module."""

import pytest

from pcdoctor.analysis.models import Issue, SystemSnapshot
from pcdoctor.report import build_report, build_markdown, build_html, export_report


class TestBuildReport:
    def test_returns_string(self) -> None:
        snapshot = SystemSnapshot(collected_at="2026-01-01T00:00:00+00:00")
        result = build_report(snapshot, [])
        assert isinstance(result, str)
        assert "PCDoctor" in result

    def test_includes_issues(self) -> None:
        snapshot = SystemSnapshot(collected_at="2026-01-01T00:00:00+00:00")
        issues = [
            Issue(title="Test issue", severity="high", confidence=0.9, source="rules", explanation="test")
        ]
        result = build_report(snapshot, issues)
        assert "Test issue" in result
        assert "90%" in result

    def test_platform_info(self) -> None:
        snapshot = SystemSnapshot(
            collected_at="2026-01-01T00:00:00+00:00",
            platform={"python_implementation": "CPython", "python_version": "3.11"},
        )
        result = build_report(snapshot, [])
        assert "CPython" in result


class TestBuildMarkdown:
    def test_returns_markdown(self) -> None:
        snapshot = SystemSnapshot(collected_at="2026-01-01T00:00:00+00:00")
        result = build_markdown(snapshot, [])
        assert result.startswith("# PCDoctor")
        assert "No issues detected" in result


class TestBuildHtml:
    def test_returns_html(self) -> None:
        snapshot = SystemSnapshot(collected_at="2026-01-01T00:00:00+00:00")
        result = build_html(snapshot, [])
        assert "<!DOCTYPE html>" in result
        assert "PCDoctor" in result


class TestExportReport:
    def test_markdown_format(self) -> None:
        snapshot = SystemSnapshot(collected_at="2026-01-01T00:00:00+00:00")
        result = export_report(snapshot, [], format="markdown")
        assert result.startswith("# PCDoctor")

    def test_html_format(self) -> None:
        snapshot = SystemSnapshot(collected_at="2026-01-01T00:00:00+00:00")
        result = export_report(snapshot, [], format="html")
        assert "<!DOCTYPE html>" in result

    def test_text_format(self) -> None:
        snapshot = SystemSnapshot(collected_at="2026-01-01T00:00:00+00:00")
        result = export_report(snapshot, [], format="text")
        assert "PCDoctor - System Diagnostic Report" in result

    def test_invalid_format(self) -> None:
        snapshot = SystemSnapshot(collected_at="2026-01-01T00:00:00+00:00")
        with pytest.raises(ValueError):
            export_report(snapshot, [], format="invalid")
