from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Issue:
    title: str
    severity: str
    confidence: float
    causes: list[str] = field(default_factory=list)
    explanation: str = ""
    source: str = "rules"
    fix_id: str | None = None
    manual_advice: str | None = None  # optional manual guidance from AI/rules

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Fix:
    fix_id: str
    title: str
    description: str
    risk: str
    run: str  # fully qualified function reference (stored as string for serialization)
    undo: str | None = None
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ActionRecord:
    timestamp: str
    action: str  # fix_id
    success: bool
    result: str = ""
    error: str | None = None
    undo_available: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SystemSnapshot:
    collected_at: str
    platform: dict[str, Any] = field(default_factory=dict)
    cpu: dict[str, Any] = field(default_factory=dict)
    memory: dict[str, Any] = field(default_factory=dict)
    disks: list[dict[str, Any]] = field(default_factory=list)
    network: dict[str, Any] = field(default_factory=dict)
    sensors: dict[str, Any] = field(default_factory=dict)
    system: dict[str, Any] = field(default_factory=dict)
    events: dict[str, Any] = field(default_factory=dict)
    collector_errors: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
