"""Collector for Python runtime information."""

from __future__ import annotations

from typing import Any

from utils.system_info import get_python_info

from .base import Collector


class PythonCollector(Collector):
    """Collect Python runtime details via :func:`utils.system_info.get_python_info`."""

    name = "platform"

    def collect(self) -> dict[str, Any]:
        """Return Python runtime information.

        The underlying helper already traps unexpected errors and returns
        ``None`` values plus an ``error`` key rather than raising, so this
        collector never crashes the snapshot build. Any error is surfaced
        through the returned dict and recorded by ``collect_snapshot``.
        """
        return get_python_info()
