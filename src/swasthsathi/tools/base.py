"""Base tool interface and shared HTTP helpers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from swasthsathi.schemas.trace import ToolResult


class BaseTool(ABC):
    """Abstract base class for all SwasthSathi agent tools."""

    name: str
    description: str

    @abstractmethod
    def parameters_schema(self) -> dict[str, Any]:
        """Return JSON-schema description of accepted arguments."""

    @abstractmethod
    async def execute(self, **kwargs: Any) -> ToolResult:
        """Execute the tool with validated keyword arguments and return a ToolResult."""

    def descriptor(self) -> dict[str, Any]:
        """Return compact tool metadata for planner prompts."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters_schema(),
        }
