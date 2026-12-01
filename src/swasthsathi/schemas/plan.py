"""Schemas for planning, step decomposition, and execution status."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class StepStatus(str, Enum):
    """Lifecycle status of an individual plan step."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    RECOVERED = "recovered"
    SKIPPED = "skipped"


class PlanStep(BaseModel):
    """Single actionable step in the agent's visible execution plan."""

    step_id: str
    order: int
    description: str
    tool_name: str
    tool_args: dict[str, Any] = Field(default_factory=dict)
    rationale: str
    fallback_tool: str | None = None
    fallback_args: dict[str, Any] | None = None
    depends_on: list[str] = Field(default_factory=list)
    status: StepStatus = StepStatus.PENDING


class ExecutionPlan(BaseModel):
    """Structured multi-step plan produced before tool execution begins."""

    plan_id: str
    goal: str
    domain_intent: str
    assumptions: list[str] = Field(default_factory=list)
    steps: list[PlanStep] = Field(default_factory=list)
    planner_backend: str = "rule_based"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
