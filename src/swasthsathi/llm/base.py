"""Abstract LLM client interface for SwasthSathi planning, reflection, and synthesis."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class LLMClient(ABC):
    """Protocol for structured JSON generation across LLM providers."""

    backend_name: str = "unknown"

    @abstractmethod
    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        task_type: str = "generic",
        context: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], int]:
        """Generate a structured JSON object and return (payload, estimated_tokens)."""
