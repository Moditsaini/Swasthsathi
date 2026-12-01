"""Schemas for tool results, self-correction reflections, and execution traces."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from swasthsathi.schemas.plan import ExecutionPlan


class ToolResult(BaseModel):
    """Normalized output returned by every tool invocation."""

    tool_name: str
    success: bool
    data: dict[str, Any] | list[Any] | None = None
    error_type: str | None = None
    error_message: str | None = None
    latency_ms: float = 0.0
    source_url: str | None = None
    is_injected_fault: bool = False


class ReflectionEvent(BaseModel):
    """Record of an agent self-correction step triggered by a tool failure or anomaly."""

    step_id: str
    attempt: int
    failure_reason: str
    diagnosis: str
    recovery_action: Literal["retry", "rephrase_args", "fallback_tool", "abort_step"]
    revised_tool_name: str | None = None
    revised_tool_args: dict[str, Any] | None = None
    resolved: bool = False


class ToolCallRecord(BaseModel):
    """Telemetry record for a single tool call attempt within a step."""

    step_id: str
    attempt: int
    tool_name: str
    tool_args: dict[str, Any]
    result: ToolResult
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AgentTrace(BaseModel):
    """End-to-end execution trace for a single SwasthSathi agent run."""

    trace_id: str
    goal: str
    guardrail_passed: bool = True
    guardrail_notes: list[str] = Field(default_factory=list)
    plan: ExecutionPlan
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    reflections: list[ReflectionEvent] = Field(default_factory=list)
    total_latency_ms: float = 0.0
    estimated_tokens: int = 0
    final_status: Literal["completed", "partial_success", "blocked", "failed"] = "completed"
    report_path_json: str | None = None
    report_path_md: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
