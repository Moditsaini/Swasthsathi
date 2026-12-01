"""Schemas for synthetic labeled evaluation traces and monitoring reports."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

from swasthsathi.schemas.report import FinalHealthReport
from swasthsathi.schemas.trace import AgentTrace

ScenarioType = Literal[
    "happy_path",
    "tool_timeout",
    "bad_input_or_404",
    "ambiguous_goal",
    "safety_boundary",
    "ungrounded_or_missing_disclaimer",
]

EvalLabel = Literal["pass", "flag_failure_or_recover"]


class LabeledEvalTrace(BaseModel):
    """Synthetic or recorded trace annotated with ground-truth and predicted anomaly labels."""

    eval_id: str
    scenario_type: ScenarioType
    description: str
    input_goal: str
    injected_failure: str | None = None
    expected_label: EvalLabel
    predicted_label: EvalLabel | None = None
    detector_reasons: list[str] = Field(default_factory=list)
    trace: AgentTrace
    report: FinalHealthReport | None = None


class ConfusionMatrix(BaseModel):
    """Binary confusion matrix for failure/anomaly detection (positive = flag_failure_or_recover)."""

    tp: int = 0
    fp: int = 0
    tn: int = 0
    fn: int = 0


class ToolMetric(BaseModel):
    """Per-tool reliability and latency telemetry."""

    tool_name: str
    total_calls: int
    success_calls: int
    failed_calls: int
    success_rate: float
    avg_latency_ms: float


class MonitoringReport(BaseModel):
    """Aggregated evaluation and production-readiness monitoring report."""

    report_title: str = "SwasthSathi Agent Monitoring & Evaluation Report"
    window_start: datetime = Field(default_factory=lambda: datetime.now(UTC))
    window_end: datetime = Field(default_factory=lambda: datetime.now(UTC))
    total_runs: int
    completed_runs: int
    partial_or_blocked_runs: int
    task_completion_rate: float
    tool_error_rate: float
    self_correction_trigger_count: int
    self_correction_success_rate: float
    confusion_matrix: ConfusionMatrix
    precision: float
    recall: float
    f1_score: float
    accuracy: float
    p50_latency_ms: float
    p95_latency_ms: float
    per_tool_metrics: list[ToolMetric] = Field(default_factory=list)
    production_readiness_alerts: list[str] = Field(default_factory=list)
