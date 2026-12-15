"""Tests for pcdoctor.analysis.ai module using mocked httpx."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from pcdoctor.analysis.ai import AIResult, OpenAICompatibleClient, analyze_with_ai
from pcdoctor.config import AppConfig


class TestAIResult:
    def test_default_empty(self) -> None:
        result = AIResult()
        assert result.issues == []
        assert result.error is None
        assert result.available is False

    def test_with_issues(self) -> None:
        result = AIResult(available=True)
        assert result.available is True


class TestOpenAICompatibleClient:
    def test_client_init(self) -> None:
        client = OpenAICompatibleClient(
            base_url="https://api.example.com/v1",
            api_key="test-key",
            model="gpt-3.5-turbo",
        )
        assert client.api_key == "test-key"
        assert client.model == "gpt-3.5-turbo"

    @patch("pcdoctor.analysis.ai.httpx.Client")
    def test_analyze_no_api_key(self, mock_client: MagicMock) -> None:
        client = OpenAICompatibleClient(
            base_url="https://api.example.com/v1",
            api_key="",
            model="gpt-3.5-turbo",
        )
        result = client.analyze({"cpu": {"usage_percent": 50}})
        assert result.available is False
        assert "No API key" in result.error

    @patch("pcdoctor.analysis.ai.httpx.Client")
    def test_analyze_network_error(self, mock_client: MagicMock) -> None:
        mock_client.side_effect = httpx.NetworkError("Connection failed")
        client = OpenAICompatibleClient(
            base_url="https://api.example.com/v1",
            api_key="test-key",
            model="gpt-3.5-turbo",
        )
        result = client.analyze({"cpu": {"usage_percent": 50}})
        assert result.available is True
        assert "network" in result.error.lower()


class TestAnalyzeWithAi:
    def test_ai_disabled(self) -> None:
        config = AppConfig(ai_enabled=False)
        result = analyze_with_ai(config, {"cpu": {"usage_percent": 50}})
        assert result.available is False
        assert "disabled" in result.error.lower()

    def test_ai_no_key(self) -> None:
        config = AppConfig(ai_enabled=True)
        with patch("pcdoctor.analysis.ai.get_api_key", return_value=None):
            result = analyze_with_ai(config, {"cpu": {"usage_percent": 50}})
        assert result.available is False
        assert "key" in result.error.lower()

