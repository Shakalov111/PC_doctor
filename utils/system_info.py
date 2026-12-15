"""Utilities for retrieving Python runtime information."""

from __future__ import annotations

import platform
import sys
from typing import Any


def get_python_info() -> dict[str, Any]:
    """Return information about the current Python runtime.

    The dictionary always contains the following keys:

    - ``python_version``: the Python version string (``sys.version``).
    - ``python_implementation``: the Python implementation
      (e.g. ``CPython``, ``PyPy``).
    - ``python_executable``: the path to the Python executable.
    - ``operating_system_platform``: the platform identifier
      (``platform.platform()``).

    If an unexpected error occurs while gathering the information, the
    affected values are returned as ``None`` instead of raising, and an
    ``error`` key describing the failure is included.

    Returns:
        A dictionary with Python runtime information.
    """
    try:
        return {
            "python_version": sys.version,
            "python_implementation": platform.python_implementation(),
            "python_executable": sys.executable,
            "operating_system_platform": platform.platform(),
        }
    except Exception as exc:  # Handle unexpected errors gracefully
        return {
            "python_version": None,
            "python_implementation": None,
            "python_executable": None,
            "operating_system_platform": None,
            "error": str(exc),
        }
