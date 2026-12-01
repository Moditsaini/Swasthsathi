"""Trace anomaly & failure detector used for evaluation precision/recall and monitoring."""

from __future__ import annotations

from swasthsathi.schemas.monitoring import EvalLabel
from swasthsathi.schemas.report import FinalHealthReport
from swasthsathi.schemas.trace import AgentTrace


class TraceAnomalyDetector:
    """Rule-based telemetry detector that flags abnormal, recovered, or unsafe agent runs."""

    def __init__(self, latency_threshold_ms: float = 20000.0) -> None:
        self.latency_threshold_ms = latency_threshold_ms

    def predict(
        self,
        trace: AgentTrace,
        report: FinalHealthReport | None = None,
    ) -> tuple[EvalLabel, list[str]]:
        reasons: list[str] = []

        if not trace.guardrail_passed or trace.final_status == "blocked":
            reasons.append("Input blocked or flagged by safety guardrail.")

        if trace.final_status in {"partial_success", "failed"}:
            reasons.append(f"Non-complete final status: {trace.final_status}.")

        failed_calls = [c for c in trace.tool_calls if not c.result.success]
        if failed_calls:
            err_types = ", ".join(sorted({c.result.error_type or "Error" for c in failed_calls}))
            reasons.append(f"Detected {len(failed_calls)} failed tool invocation(s): {err_types}.")

        if trace.reflections:
            reasons.append(f"Triggered {len(trace.reflections)} self-correction reflection event(s).")

        if trace.total_latency_ms > self.latency_threshold_ms:
            reasons.append(
                f"Latency {trace.total_latency_ms:.1f} ms exceeded SLA {self.latency_threshold_ms:.1f} ms."
            )

        if report is not None:
            if "MEDICAL DISCLAIMER" not in report.medical_disclaimer.upper():
                reasons.append("Output missing mandatory medical safety disclaimer.")
            if trace.final_status == "completed" and not report.citations:
                reasons.append("Completed report has zero verifiable citations (ungrounded risk).")

        label: EvalLabel = "flag_failure_or_recover" if reasons else "pass"
        return label, reasons
