"""Unit tests for pcdoctor.analysis.models."""

from __future__ import annotations

from pcdoctor.analysis.models import Issue


def test_issue_has_manual_advice_field() -> None:
    """Issue should have manual_advice field defaulting to None."""
    issue = Issue(title="Test", severity="medium", confidence=0.5)
    assert issue.manual_advice is None


def test_issue_manual_advice_can_be_set() -> None:
    """Issue manual_advice should accept a string value."""
    issue = Issue(title="Test", severity="medium", confidence=0.5, manual_advice="Check logs")
    assert issue.manual_advice == "Check logs"


def test_issue_to_dict_includes_manual_advice() -> None:
    """Issue.to_dict() should include manual_advice key."""
    issue = Issue(title="Test", severity="medium", confidence=0.5, manual_advice="Test advice")
    d = issue.to_dict()
    assert d["manual_advice"] == "Test advice"


def test_issue_to_dict_without_manual_advice() -> None:
    """Issue.to_dict() should not include manual_advice when None (dataclass behavior)."""
    issue = Issue(title="Test", severity="medium", confidence=0.5)
    d = issue.to_dict()
    # dataclass asdict includes the field even if None
    assert "manual_advice" in d
    assert d["manual_advice"] is None


def test_issue_to_dict_preserves_other_fields() -> None:
    """Issue.to_dict() should preserve all other fields."""
    issue = Issue(
        title="Disk full",
        severity="high",
        confidence=0.99,
        causes=["Full disk"],
        explanation="C drive is full",
        source="rules",
        fix_id="run_cleanup",
        manual_advice="Free some space",
    )
    d = issue.to_dict()
    assert d["title"] == "Disk full"
    assert d["severity"] == "high"
    assert d["confidence"] == 0.99
    assert d["causes"] == ["Full disk"]
    assert d["explanation"] == "C drive is full"
    assert d["source"] == "rules"
    assert d["fix_id"] == "run_cleanup"
    assert d["manual_advice"] == "Free some space"