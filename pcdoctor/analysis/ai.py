"""AI analyzer -- LLM client, prompts, and response validation.

Complements the rules engine by explaining causes in plain language,
combining several symptoms, and finding problems without ready-made rules.

All free cloud services compatible with the OpenAI format (Groq, Google AI
Studio, OpenRouter) share one implementation; only ``base_url``, API key,
and model name differ. New providers can be added through configuration.

The AI chooses only a ``fix_id`` from the whitelist; arbitrary commands
are impossible. All responses are validated against a schema.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

import httpx

from pcdoctor.analysis.models import Issue
from pcdoctor.config import AppConfig, get_api_key
from pcdoctor.fixes.registry import is_valid_fix_id, list_fixes


class AIResult:
    """Result from an AI analysis."""

    def __init__(
        self,
        issues: list[Issue] | None = None,
        error: str | None = None,
        available: bool = False,
    ) -> None:
        self.issues: list[Issue] = issues or []
        self.error: str | None = error
        self.available: bool = available


@runtime_checkable
class LLMClient(Protocol):
    """Protocol for AI providers. Compatible with the OpenAI API format."""

    def analyze(self, report: dict[str, Any]) -> AIResult:
        """Analyze a masked, compressed report and return issues."""
        ...


class OpenAICompatibleClient:
    """LLM client for OpenAI-compatible APIs (Groq, Google AI Studio, OpenRouter, etc.)."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def analyze(self, report: dict[str, Any]) -> AIResult:
        """Send a report to the model and parse the structured JSON response."""
        if not self.api_key:
            return AIResult(
                error="No API key configured; AI analysis unavailable",
                available=False,
            )

        fix_catalog = list_fixes()
        fix_descriptions = "\n".join(
            f"- {f.fix_id}: {f.title} -- {f.description} (risk: {f.risk})"
            for f in fix_catalog
        )

        system_prompt = (
            "You are PCDoctor's AI diagnostic assistant. "
            "Analyze the masked system report below and return ONLY a JSON object "
            "with an 'issues' array. Each issue must have: title, severity "
            "('high', 'medium', or 'low'), confidence (0.0-1.0), causes (array of strings), "
            "explanation (string), fix_id (one of the allowed fix IDs below, or null), "
            "and manual_advice (string or null).\n\n"
            "Allowed fix_id values:\n"
            f"{fix_descriptions}\n\n"
            "If a fix_id is not in the whitelist, set it to null and provide manual_advice instead. "
            "Do not invent commands or actions outside the whitelist. "
            "If no issues are found, return {\"issues\": []}."
        )

        user_prompt = (
            "System report (masked, compressed):\n"
            f"{json.dumps(report, indent=2, separators=(',', ':'), ensure_ascii=False)}\n\n"
            "Return ONLY the JSON object with the issues array."
        )

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.1,
                        "max_tokens": 1500,
                    },
                )
        except httpx.TimeoutException:
            return AIResult(error="AI request timed out", available=True)
        except httpx.NetworkError as exc:
            return AIResult(error=f"AI network error: {exc}", available=True)
        except Exception as exc:  # Handle unexpected errors gracefully
            return AIResult(error=f"AI request failed: {type(exc).__name__}: {exc}", available=True)

        if response.status_code == 429:
            return AIResult(error="AI rate limit exceeded (429)", available=True)
        if response.status_code == 401:
            return AIResult(error="Invalid AI API key", available=True)
        if response.status_code != 200:
            return AIResult(error=f"AI request failed with HTTP {response.status_code}", available=True)

        try:
            data = response.json()
        except json.JSONDecodeError:
            return AIResult(
                error="AI returned malformed JSON; unable to parse response",
                available=True,
            )

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            return AIResult(error="AI response missing expected content", available=True)

        # Parse the JSON content from the model's response
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            parsed = self._extract_json_from_text(content)
            if parsed is None:
                return AIResult(
                    error="AI response could not be parsed as JSON",
                    available=True,
                )

        return self._validate_and_convert(parsed)

    def _extract_json_from_text(self, text: str) -> dict[str, Any] | None:
        """Try to extract a JSON object from text that may contain markdown."""
        import re

        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass

        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass

        return None

    def _validate_and_convert(self, parsed: dict[str, Any]) -> AIResult:
        """Validate the AI response schema and convert to Issue objects."""
        if not isinstance(parsed, dict) or "issues" not in parsed:
            return AIResult(error="AI response missing 'issues' array", available=True)

        issues_raw = parsed["issues"]
        if not isinstance(issues_raw, list):
            return AIResult(error="AI 'issues' is not an array", available=True)

        issues: list[Issue] = []
        for item in issues_raw:
            if not isinstance(item, dict):
                continue
            fix_id = item.get("fix_id")
            if fix_id is not None and not is_valid_fix_id(fix_id):
                item["fix_id"] = None
                if not item.get("manual_advice"):
                    item["manual_advice"] = f"Review: {item.get('title', 'unknown issue')}"

            issues.append(
                Issue(
                    title=str(item.get("title", "Untitled issue")),
                    severity=str(item.get("severity", "medium")),
                    confidence=float(item.get("confidence", 0.5)),
                    causes=list(item.get("causes", [])) if isinstance(item.get("causes"), list) else [],
                    explanation=str(item.get("explanation", "")),
                    source="ai",
                    fix_id=fix_id,
                    manual_advice=item.get("manual_advice"),
                )
            )

        return AIResult(issues=issues, available=True)


def analyze_with_ai(
    config: AppConfig,
    report: dict[str, Any],
) -> AIResult:
    """Convenience function: run AI analysis if configured and enabled."""
    if not config.ai_enabled:
        return AIResult(error="AI analysis is disabled in settings", available=False)

    api_key = get_api_key()
    if not api_key:
        return AIResult(error="No API key stored in Windows Credential Manager", available=False)

    client = OpenAICompatibleClient(
        base_url=config.ai_base_url,
        api_key=api_key,
        model=config.ai_model,
    )
    return client.analyze(report)