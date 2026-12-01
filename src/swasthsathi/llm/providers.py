"""LLM provider implementations (Gemini HTTP, OpenAI HTTP, and deterministic RuleBased fallback)."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from swasthsathi.config import Settings
from swasthsathi.llm.base import LLMClient


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


class GeminiHTTPClient(LLMClient):
    """Lightweight async Gemini REST client using httpx with transient model fallback."""

    backend_name = "gemini"
    _FALLBACK_MODELS = ("gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-flash-latest")

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.5-flash-lite",
        timeout: float = 20.0,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        task_type: str = "generic",
        context: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], int]:
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        candidates_to_try = [self.model, *[m for m in self._FALLBACK_MODELS if m != self.model]]
        last_exc: Exception | None = None

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for model_name in candidates_to_try:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model_name}:generateContent"
                )
                resp = await client.post(
                    url,
                    headers={"x-goog-api-key": self.api_key},
                    json=payload,
                )
                if resp.status_code in {404, 429, 503}:
                    last_exc = httpx.HTTPStatusError(
                        f"Gemini model '{model_name}' returned HTTP {resp.status_code}",
                        request=resp.request,
                        response=resp,
                    )
                    continue
                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates", [])
                raw_text = candidates[0]["content"]["parts"][0]["text"]
                usage = data.get("usageMetadata", {})
                tokens = int(
                    usage.get("totalTokenCount", max(1, (len(user_prompt) + len(raw_text)) // 4))
                )
                return _extract_json_block(raw_text), tokens

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No Gemini models available to handle request.")


class OpenAIHTTPClient(LLMClient):
    """Lightweight async OpenAI Chat Completions REST client using httpx."""

    backend_name = "openai"

    def __init__(self, api_key: str, model: str = "gpt-4o-mini", timeout: float = 20.0) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        task_type: str = "generic",
        context: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], int]:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        raw_text = data["choices"][0]["message"]["content"]
        tokens = int(
            data.get("usage", {}).get(
                "total_tokens", max(1, (len(user_prompt) + len(raw_text)) // 4)
            )
        )
        return _extract_json_block(raw_text), tokens


class RuleBasedMedicalLLMClient(LLMClient):
    """Deterministic zero-key fallback client.

    Allows SwasthSathi to run and be evaluated end-to-end against live public biomedical
    APIs even when no external LLM API key is configured.
    """

    backend_name = "rule_based"

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        task_type: str = "generic",
        context: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], int]:
        # Rule-based modules consume structured context directly via deterministic logic
        # in Planner, Reflector, and Synthesizer when backend_name == "rule_based".
        estimated_tokens = max(50, len(user_prompt) // 4)
        return {"backend": "rule_based", "task_type": task_type, "context": context or {}}, estimated_tokens


def create_llm_client(settings: Settings | None = None) -> LLMClient:
    """Factory returning the configured LLMClient."""
    cfg = settings or Settings()
    provider = cfg.resolved_provider()
    if provider == "gemini" and cfg.gemini_api_key:
        return GeminiHTTPClient(
            api_key=cfg.gemini_api_key,
            model=cfg.gemini_model,
            timeout=cfg.http_timeout_seconds,
        )
    if provider == "openai" and cfg.openai_api_key:
        return OpenAIHTTPClient(
            api_key=cfg.openai_api_key,
            model=cfg.openai_model,
            timeout=cfg.http_timeout_seconds,
        )
    return RuleBasedMedicalLLMClient()
