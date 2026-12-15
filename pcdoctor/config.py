"""Application settings and secret management.

Settings are stored in ``config.toml`` next to the application data folder.
The API key is kept in the Windows secret store (Credential Manager) via the
``keyring`` library, never in an open configuration file and never in logs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomllib


@dataclass
class AppConfig:
    """Application configuration loaded from config.toml and keyring."""

    ai_provider: str = "gemini"
    ai_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    ai_model: str = "gemini-1.5-flash"
    ai_enabled: bool = False

    disk_warning_percent: float = 90.0
    ram_free_warning_percent: float = 10.0
    cpu_warning_percent: float = 90.0
    cpu_temperature_warning_c: float = 85.0
    repeated_event_count: int = 5

    require_confirmation: bool = True
    auto_execute_low_risk: bool = False
    dry_run: bool = False

    data_dir: str = "%APPDATA%\\PCDoctor"

    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ai_provider": self.ai_provider,
            "ai_base_url": self.ai_base_url,
            "ai_model": self.ai_model,
            "ai_enabled": self.ai_enabled,
            "disk_warning_percent": self.disk_warning_percent,
            "ram_free_warning_percent": self.ram_free_warning_percent,
            "cpu_warning_percent": self.cpu_warning_percent,
            "cpu_temperature_warning_c": self.cpu_temperature_warning_c,
            "repeated_event_count": self.repeated_event_count,
            "require_confirmation": self.require_confirmation,
            "auto_execute_low_risk": self.auto_execute_low_risk,
            "dry_run": self.dry_run,
            "data_dir": self.data_dir,
            "extra": self.extra,
        }


_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.toml"


def load_config() -> AppConfig:
    """Load configuration from config.toml if present, otherwise defaults."""
    config = AppConfig()
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "rb") as f:
                data = tomllib.load(f)
            ai = data.get("ai", {})
            config.ai_provider = ai.get("provider", config.ai_provider)
            config.ai_base_url = ai.get("base_url", config.ai_base_url)
            config.ai_model = ai.get("model", config.ai_model)
            config.ai_enabled = ai.get("enabled", config.ai_enabled)

            rules = data.get("rules", {})
            config.disk_warning_percent = rules.get("disk_warning_percent", config.disk_warning_percent)
            config.ram_free_warning_percent = rules.get("ram_free_warning_percent", config.ram_free_warning_percent)
            config.cpu_warning_percent = rules.get("cpu_warning_percent", config.cpu_warning_percent)
            config.cpu_temperature_warning_c = rules.get("cpu_temperature_warning_c", config.cpu_temperature_warning_c)
            config.repeated_event_count = rules.get("repeated_event_count", config.repeated_event_count)

            safety = data.get("safety", {})
            config.require_confirmation = safety.get("require_confirmation", config.require_confirmation)
            config.auto_execute_low_risk = safety.get("auto_execute_low_risk", config.auto_execute_low_risk)
            config.dry_run = safety.get("dry_run", config.dry_run)

            storage = data.get("storage", {})
            config.data_dir = storage.get("data_dir", config.data_dir)

            config.extra = {k: v for k, v in data.items() if k not in ("ai", "rules", "safety", "storage")}
        except (tomllib.TOMLDecodeError, OSError):
            pass
    return config


def save_config(config: AppConfig) -> None:
    """Persist configuration to config.toml (non-secret fields only)."""
    data: dict[str, Any] = {}
    data["ai"] = {
        "provider": config.ai_provider,
        "base_url": config.ai_base_url,
        "model": config.ai_model,
        "enabled": config.ai_enabled,
    }
    data["rules"] = {
        "disk_warning_percent": config.disk_warning_percent,
        "ram_free_warning_percent": config.ram_free_warning_percent,
        "cpu_warning_percent": config.cpu_warning_percent,
        "cpu_temperature_warning_c": config.cpu_temperature_warning_c,
        "repeated_event_count": config.repeated_event_count,
    }
    data["safety"] = {
        "require_confirmation": config.require_confirmation,
        "auto_execute_low_risk": config.auto_execute_low_risk,
        "dry_run": config.dry_run,
    }
    data["storage"] = {
        "data_dir": config.data_dir,
    }
    if config.extra:
        data.update(config.extra)

    try:
        import tomli_w  # type: ignore
        with open(_CONFIG_PATH, "wb") as f:
            tomli_w.dump(data, f)
    except ImportError:
        pass


# Secret management ---------------------------------------------------------

_SERVICE_NAME = "PCDoctor"


def get_api_key() -> str | None:
    """Retrieve the stored AI API key from the Windows secret store.

    Returns ``None`` if no key is stored or keyring is unavailable.
    """
    try:
        import keyring  # type: ignore
        return keyring.get_password(_SERVICE_NAME, "api_key")
    except ImportError:
        return None


def set_api_key(key: str) -> None:
    """Store the AI API key in the Windows secret store."""
    try:
        import keyring  # type: ignore
        keyring.set_password(_SERVICE_NAME, "api_key", key)
    except ImportError:
        pass


def delete_api_key() -> None:
    """Remove the stored AI API key from the secret store."""
    try:
        import keyring  # type: ignore
        keyring.delete_password(_SERVICE_NAME, "api_key")
    except (ImportError, keyring.errors.PasswordDeleteError):  # type: ignore[attr-defined]
        pass