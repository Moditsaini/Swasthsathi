"""Tool registry and deliberate fault-injection harness for robustness testing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from swasthsathi.config import Settings
from swasthsathi.schemas.trace import ToolResult
from swasthsathi.tools.base import BaseTool
from swasthsathi.tools.calculator import ClinicalCalculatorTool
from swasthsathi.tools.clinical_trials import ClinicalTrialsTool
from swasthsathi.tools.openfda import OpenFDADrugTool
from swasthsathi.tools.pubmed import PubMedSearchTool


@dataclass
class FaultInjector:
    """Injects controlled failures into tool calls to verify self-correction.

    Spec format: "<fault_type>:<tool_name>[:always]"
    Supported fault_type values:
      - timeout
      - http_500
      - empty_result
      - malformed_json
      - bad_units
    """

    spec: str | None = None
    _triggered_counts: dict[str, int] = field(default_factory=dict)

    def should_inject(self, tool_name: str) -> str | None:
        if not self.spec:
            return None
        parts = [p.strip() for p in self.spec.split(":") if p.strip()]
        if len(parts) < 2:
            return None
        fault_type, target_tool = parts[0], parts[1]
        always = len(parts) >= 3 and parts[2] == "always"
        if target_tool not in {tool_name, "*"}:
            return None

        key = f"{fault_type}:{tool_name}"
        count = self._triggered_counts.get(key, 0)
        if not always and count >= 1:
            return None
        self._triggered_counts[key] = count + 1
        return fault_type

    def make_fault_result(self, tool_name: str, fault_type: str) -> ToolResult:
        mapping = {
            "timeout": (
                "TimeoutError",
                f"[Simulated Fault] Upstream API timeout while calling '{tool_name}'.",
            ),
            "http_500": (
                "HTTPStatusError",
                f"[Simulated Fault] {tool_name} returned HTTP 500 Internal Server Error.",
            ),
            "empty_result": (
                "EmptyResult",
                f"[Simulated Fault] {tool_name} returned zero matching records.",
            ),
            "malformed_json": (
                "SchemaError",
                f"[Simulated Fault] {tool_name} returned malformed JSON payload.",
            ),
            "bad_units": (
                "UnitMismatchError",
                "[Simulated Fault] Received 'weight_lbs' instead of 'weight_kg'.",
            ),
        }
        err_type, err_msg = mapping.get(
            fault_type,
            ("SimulatedFaultError", f"[Simulated Fault] {fault_type} on {tool_name}"),
        )
        return ToolResult(
            tool_name=tool_name,
            success=False,
            error_type=err_type,
            error_message=err_msg,
            latency_ms=42.0,
            is_injected_fault=True,
        )


class ToolRegistry:
    """Central registry for discovering and invoking SwasthSathi tools."""

    def __init__(
        self,
        settings: Settings | None = None,
        fault_injector: FaultInjector | None = None,
    ) -> None:
        self.settings = settings or Settings()
        self.fault_injector = fault_injector or FaultInjector()
        self._tools: dict[str, BaseTool] = {}
        self.register(OpenFDADrugTool(self.settings))
        self.register(PubMedSearchTool(self.settings))
        self.register(ClinicalTrialsTool(self.settings))
        self.register(ClinicalCalculatorTool())

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def list_descriptors(self) -> list[dict[str, Any]]:
        return [tool.descriptor() for tool in self._tools.values()]

    async def invoke(self, tool_name: str, **kwargs: Any) -> ToolResult:
        tool = self._tools.get(tool_name)
        if tool is None:
            return ToolResult(
                tool_name=tool_name,
                success=False,
                error_type="UnknownToolError",
                error_message=f"Tool '{tool_name}' is not registered.",
                latency_ms=0.0,
            )

        if fault := self.fault_injector.should_inject(tool_name):
            return self.fault_injector.make_fault_result(tool_name, fault)

        return await tool.execute(**kwargs)
