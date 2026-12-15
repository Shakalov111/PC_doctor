from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Collector(ABC):
    """Common interface for all system data collectors."""

    name: str

    @abstractmethod
    def collect(self) -> dict[str, Any]:
        """Collect one section of the system snapshot."""
        raise NotImplementedError
