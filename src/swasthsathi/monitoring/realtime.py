"""Real-time error tracking, SSE monitoring bus, and live project diagnostics."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from swasthsathi.config import Settings
from swasthsathi.llm.providers import create_llm_client
from swasthsathi.monitoring.detector import TraceAnomalyDetector
from swasthsathi.schemas.trace import AgentTrace
from swasthsathi.tools.calculator import ClinicalCalculatorTool
from swasthsathi.tools.clinical_trials import ClinicalTrialsTool
from swasthsathi.tools.openfda import OpenFDADrugTool
from swasthsathi.tools.pubmed import PubMedSearchTool


class ErrorEvent(BaseModel):
    """Structured real-time error or anomaly captured from agent runs or diagnostics."""

    event_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    severity: Literal["error", "warning", "info"]
    source: str
    summary: str
    detail: str
    trace_id: str | None = None


class DiagnosticCheck(BaseModel):
    """Result of probing a single SwasthSathi subsystem."""

    name: str
    status: Literal["pass", "fail", "warn"]
    latency_ms: float
    message: str


class RealtimeMonitor:
    """In-process real-time error feed + SSE pub/sub for SwasthSathi."""

    def __init__(self, log_file: Path = Path("outputs/error_events.jsonl")) -> None:
        self.log_file = log_file
        self._events: deque[ErrorEvent] = deque(maxlen=100)
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._counter = 0
        self._load_existing()

    def _load_existing(self) -> None:
        if not self.log_file.exists():
            return
        for line in self.log_file.read_text(encoding="utf-8").splitlines()[-50:]:
            if not line.strip():
                continue
            try:
                self._events.append(ErrorEvent.model_validate_json(line))
            except Exception as exc:  # noqa: BLE001
                logging.getLogger(__name__).warning("Skipping malformed error event line: %s", exc)

    def record(
        self,
        severity: Literal["error", "warning", "info"],
        source: str,
        summary: str,
        detail: str,
        trace_id: str | None = None,
    ) -> ErrorEvent:
        self._counter += 1
        ev = ErrorEvent(
            event_id=f"err_{int(datetime.now(UTC).timestamp())}_{self._counter}",
            severity=severity,
            source=source,
            summary=summary,
            detail=detail,
            trace_id=trace_id,
        )
        self._events.appendleft(ev)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        with self.log_file.open("a", encoding="utf-8") as fh:
            fh.write(ev.model_dump_json() + "\n")

        self.broadcast("monitor_event", ev.model_dump(mode="json"))
        return ev

    def record_trace_anomalies(self, trace: AgentTrace) -> list[ErrorEvent]:
        """Inspect a completed AgentTrace and emit real-time events for any failures/anomalies."""
        recorded: list[ErrorEvent] = []
        for call in trace.tool_calls:
            if not call.result.success:
                sev: Literal["error", "warning"] = (
                    "warning" if call.result.is_injected_fault else "error"
                )
                recorded.append(
                    self.record(
                        severity=sev,
                        source=f"tool:{call.tool_name}",
                        summary=f"{call.tool_name} failed ({call.result.error_type or 'Error'})",
                        detail=call.result.error_message or "Unknown tool error",
                        trace_id=trace.trace_id,
                    )
                )

        if not trace.guardrail_passed:
            recorded.append(
                self.record(
                    severity="warning",
                    source="guardrail",
                    summary="Request blocked by safety guardrail",
                    detail="; ".join(trace.guardrail_notes) or trace.goal,
                    trace_id=trace.trace_id,
                )
            )

        if trace.final_status in {"failed", "partial_success"}:
            recorded.append(
                self.record(
                    severity="error",
                    source="orchestrator",
                    summary=f"Run ended with status '{trace.final_status}'",
                    detail=f"Goal: {trace.goal[:140]}",
                    trace_id=trace.trace_id,
                )
            )
        return recorded

    def recent_events(self, limit: int = 40) -> list[dict[str, Any]]:
        return [ev.model_dump(mode="json") for ev in list(self._events)[:limit]]

    def broadcast(self, event_type: str, data: dict[str, Any]) -> None:
        payload = {"type": event_type, "data": data}
        for q in list(self._subscribers):
            q.put_nowait(payload)

    async def subscribe(self) -> AsyncGenerator[dict[str, Any], None]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subscribers.add(queue)
        try:
            yield {
                "type": "snapshot",
                "data": {"events": self.recent_events(30)},
            }
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield msg
                except TimeoutError:
                    yield {"type": "heartbeat", "data": {"ts": datetime.now(UTC).isoformat()}}
        finally:
            self._subscribers.discard(queue)


async def run_project_diagnostics(
    settings: Settings,
    monitor: RealtimeMonitor,
    frontend_dist_dir: Path,
) -> dict[str, Any]:
    """Probe LLM backend, live biomedical APIs, frontend bundle, and runtime traces for errors."""
    checks: list[DiagnosticCheck] = []

    # 1. Frontend bundle check
    dist_ok = (frontend_dist_dir / "index.html").exists()
    checks.append(
        DiagnosticCheck(
            name="frontend_bundle",
            status="pass" if dist_ok else "fail",
            latency_ms=0.2,
            message=(
                f"React TypeScript bundle ready at {frontend_dist_dir}"
                if dist_ok
                else f"Missing {frontend_dist_dir / 'index.html'} (run npm.cmd run build in frontend/)"
            ),
        )
    )

    # 2. LLM backend probe
    llm = create_llm_client(settings)
    t0 = asyncio.get_running_loop().time()
    if llm.backend_name == "rule_based":
        checks.append(
            DiagnosticCheck(
                name="llm_backend",
                status="warn",
                latency_ms=0.1,
                message="Using deterministic rule_based fallback (no external API key configured).",
            )
        )
    else:
        try:
            await llm.generate_json(
                "Return JSON with key ok=true.",
                "health ping",
                task_type="diagnostic",
            )
            lat = round((asyncio.get_running_loop().time() - t0) * 1000, 1)
            checks.append(
                DiagnosticCheck(
                    name="llm_backend",
                    status="pass",
                    latency_ms=lat,
                    message=f"{llm.backend_name} ({getattr(llm, 'model', 'default')}) responded 200 OK.",
                )
            )
        except Exception as exc:  # noqa: BLE001
            lat = round((asyncio.get_running_loop().time() - t0) * 1000, 1)
            checks.append(
                DiagnosticCheck(
                    name="llm_backend",
                    status="fail",
                    latency_ms=lat,
                    message=str(exc),
                )
            )
            monitor.record("error", "diagnostics:llm", "LLM backend probe failed", str(exc))

    # 3. Deterministic clinical calculator check
    calc_res = await ClinicalCalculatorTool().execute(
        metric="egfr_ckd_epi_2021", creatinine_mg_dl=1.4, age=64, sex="male"
    )
    checks.append(
        DiagnosticCheck(
            name="tool_clinical_calculator",
            status="pass" if calc_res.success else "fail",
            latency_ms=calc_res.latency_ms,
            message=(
                f"eGFR={calc_res.data.get('egfr')} {calc_res.data.get('unit')}"
                if calc_res.success and isinstance(calc_res.data, dict)
                else (calc_res.error_message or "Calculator failed")
            ),
        )
    )

    # 4. Live API probes in parallel
    openfda_res, pubmed_res, trials_res = await asyncio.gather(
        OpenFDADrugTool(settings).execute(drug_name="metformin", include_adverse_events=False),
        PubMedSearchTool(settings).execute(query="metformin", max_results=1),
        ClinicalTrialsTool(settings).execute(condition_or_query="diabetes", status="RECRUITING", max_results=1),
    )

    for name, res in (
        ("tool_openfda", openfda_res),
        ("tool_pubmed", pubmed_res),
        ("tool_clinical_trials", trials_res),
    ):
        checks.append(
            DiagnosticCheck(
                name=name,
                status="pass" if res.success else "fail",
                latency_ms=res.latency_ms,
                message="Live API OK" if res.success else f"{res.error_type}: {res.error_message}",
            )
        )
        if not res.success:
            monitor.record(
                "error",
                f"diagnostics:{name}",
                f"{name} live probe failed",
                f"{res.error_type}: {res.error_message}",
            )

    # 5. Scan runtime traces.jsonl for recorded errors/anomalies
    traces_file = settings.output_dir / "traces.jsonl"
    detector = TraceAnomalyDetector()
    trace_anomalies = 0
    total_runtime_traces = 0
    if traces_file.exists():
        for ln in traces_file.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            total_runtime_traces += 1
            tr = AgentTrace.model_validate_json(ln)
            label, _reasons = detector.predict(tr)
            if label == "flag_failure_or_recover":
                trace_anomalies += 1

    checks.append(
        DiagnosticCheck(
            name="runtime_trace_scan",
            status="warn" if trace_anomalies > 0 else "pass",
            latency_ms=1.0,
            message=(
                f"Scanned {total_runtime_traces} runtime trace(s): "
                f"{trace_anomalies} trace(s) had tool failures, reflections, or guardrail blocks."
            ),
        )
    )

    failed_count = sum(1 for c in checks if c.status == "fail")
    overall = "issues_detected" if failed_count > 0 else "healthy"
    return {
        "status": overall,
        "failed_checks": failed_count,
        "checks": [c.model_dump() for c in checks],
        "recent_errors": monitor.recent_events(30),
    }
