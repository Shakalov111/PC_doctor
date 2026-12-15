"""Tests for pcdoctor.config module."""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pcdoctor.config import AppConfig, delete_api_key, get_api_key, load_config, save_config, set_api_key


class TestAppConfigDefaults:
    def test_default_values(self) -> None:
        config = AppConfig()
        assert config.ai_enabled is False
        assert config.ai_provider == "gemini"
        assert config.disk_warning_percent == 90.0
        assert config.require_confirmation is True
        assert config.data_dir == "%APPDATA%\\PCDoctor"

    def test_to_dict(self) -> None:
        config = AppConfig()
        d = config.to_dict()
        assert d["ai_enabled"] is False
        assert d["disk_warning_percent"] == 90.0


class TestLoadConfig:
    def test_loads_defaults_when_no_file(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # Point config path to a non-existent file
        import pcdoctor.config as config_module
        monkeypatch.setattr(config_module, "_CONFIG_PATH", Path("/nonexistent/config.toml"))
        config = load_config()
        assert config.ai_enabled is False
        assert config.disk_warning_percent == 90.0


class TestApiKey:
    @patch("keyring.get_password")
    @patch("keyring.set_password")
    @patch("keyring.delete_password")
    def test_get_set_delete_key(
        self, mock_delete: MagicMock, mock_set: MagicMock, mock_get: MagicMock
    ) -> None:
        mock_get.return_value = "test-key-123"

        set_api_key("test-key-123")
        mock_set.assert_called_once_with("PCDoctor", "api_key", "test-key-123")

        assert get_api_key() == "test-key-123"
        mock_get.assert_called_with("PCDoctor", "api_key")

        delete_api_key()
        mock_delete.assert_called_once_with("PCDoctor", "api_key")
