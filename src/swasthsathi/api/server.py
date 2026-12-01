"""Unified FastAPI server hosting the React TypeScript SPA, agent APIs, and real-time monitoring."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from swasthsathi import __version__
from swasthsathi.agent.orchestrator import SwasthSathiAgent
from swasthsathi.config import Settings
from swasthsathi.evals.evaluate import run_evaluation_suite
from swasthsathi.monitoring.dashboard import build_monitoring_report
from swasthsathi.monitoring.detector import TraceAnomalyDetector
from swasthsathi.monitoring.logger import render_report_markdown, save_run_outputs
from swasthsathi.monitoring.realtime import RealtimeMonitor, run_project_diagnostics
from swasthsathi.schemas.monitoring import LabeledEvalTrace, MonitoringReport
from swasthsathi.schemas.report import FinalHealthReport
from swasthsathi.schemas.trace import AgentTrace
from swasthsathi.tools.registry import ToolRegistry

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class RunGoalRequest(BaseModel):
    """Request payload for running the SwasthSathi agent."""

    goal: str = Field(..., min_length=1, description="Natural-language clinical/health goal")
    simulate_failure: str | None = Field(
        default=None,
        description="Optional fault injection spec, e.g. 'http_500:openfda_drug_lookup:always'",
    )


class RunGoalResponse(BaseModel):
    """Response payload returning full trace, structured report, and markdown."""

    trace: AgentTrace
    report: FinalHealthReport
    report_markdown: str


class EvalRunRequest(BaseModel):
    """Request payload to trigger synthetic evaluation suite."""

    live: bool = False


def _serialize_event_payload(payload: dict[str, Any]) -> dict[str, Any]:
    serialized: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, BaseModel):
            serialized[key] = value.model_dump(mode="json")
        else:
            serialized[key] = value
    return serialized


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create unified FastAPI app serving React TypeScript UI + AI & Real-Time Monitoring APIs."""
    cfg = settings or Settings()
    frontend_dist_dir = PROJECT_ROOT / "frontend" / "dist"
    monitor = RealtimeMonitor(log_file=cfg.output_dir / "error_events.jsonl")

    api = FastAPI(
        title="SwasthSathi Unified AI & Monitoring Platform",
        version=__version__,
        description=(
            "Single-stack FastAPI + React TypeScript platform for SwasthSathi "
            "(Plan-Execute-Reflect-Verify agent, live biomedical tools, SSE traces, "
            "and real-time error monitoring)."
        ),
    )

    api.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @api.middleware("http")
    async def capture_http_errors(request: Request, call_next: Any) -> Any:
        try:
            response = await call_next(request)
            if response.status_code >= 500:
                monitor.record(
                    "error",
                    f"http:{request.url.path}",
                    f"HTTP {response.status_code} on {request.method} {request.url.path}",
                    "Server returned 5xx response.",
                )
            return response
        except Exception as exc:  # noqa: BLE001
            monitor.record(
                "error",
                f"http:{request.url.path}",
                f"Unhandled exception on {request.method} {request.url.path}",
                str(exc),
            )
            return JSONResponse(status_code=500, content={"detail": str(exc)})

    @api.get("/health")
    async def health() -> dict[str, Any]:
        registry = ToolRegistry(settings=cfg)
        return {
            "status": "ok",
            "service": "swasthsathi-unified",
            "version": __version__,
            "llm_provider": cfg.resolved_provider(),
            "llm_model": (
                cfg.gemini_model
                if cfg.resolved_provider() == "gemini"
                else cfg.openai_model
                if cfg.resolved_provider() == "openai"
                else "deterministic"
            ),
            "tools_count": len(registry.list_descriptors()),
            "error_events_count": len(monitor.recent_events(100)),
        }

    @api.get("/api/health")
    async def api_health() -> dict[str, Any]:
        fa_health = await health()
        return {
            "status": "ok",
            "stack": "React + TypeScript + FastAPI",
            "fastapi": fa_health,
        }

    @api.get("/api/tools")
    async def list_tools() -> dict[str, Any]:
        registry = ToolRegistry(settings=cfg)
        return {"tools": registry.list_descriptors()}

    @api.post("/api/agent/run", response_model=RunGoalResponse)
    async def run_agent(req: RunGoalRequest) -> RunGoalResponse:
        agent = SwasthSathiAgent(
            settings=cfg,
            fault_spec=req.simulate_failure or None,
        )
        trace, report = await agent.run(req.goal)
        save_run_outputs(trace, report, cfg.output_dir)
        monitor.record_trace_anomalies(trace)
        monitor.broadcast("trace_completed", {"trace_id": trace.trace_id, "status": trace.final_status})
        return RunGoalResponse(
            trace=trace,
            report=report,
            report_markdown=render_report_markdown(report),
        )

    @api.post("/api/agent/run/stream")
    async def stream_agent_run(req: RunGoalRequest) -> StreamingResponse:
        queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()

        def on_event(event_type: str, payload: dict[str, Any]) -> None:
            queue.put_nowait((event_type, _serialize_event_payload(payload)))

        async def runner() -> None:
            try:
                agent = SwasthSathiAgent(
                    settings=cfg,
                    fault_spec=req.simulate_failure or None,
                    on_event=on_event,
                )
                trace, report = await agent.run(req.goal)
                save_run_outputs(trace, report, cfg.output_dir)
                monitor.record_trace_anomalies(trace)
                monitor.broadcast(
                    "trace_completed",
                    {"trace_id": trace.trace_id, "status": trace.final_status},
                )
                await queue.put(
                    (
                        "final_result",
                        {
                            "trace": trace.model_dump(mode="json"),
                            "report": report.model_dump(mode="json"),
                            "report_markdown": render_report_markdown(report),
                        },
                    )
                )
            except Exception as exc:  # noqa: BLE001
                monitor.record("error", "agent_stream", "Agent stream failed", str(exc))
                await queue.put(("error", {"message": str(exc)}))
            finally:
                await queue.put(None)

        async def event_stream() -> AsyncGenerator[str, None]:
            task = asyncio.create_task(runner())
            try:
                while True:
                    item = await queue.get()
                    if item is None:
                        break
                    ev_type, data = item
                    yield f"event: {ev_type}\ndata: {json.dumps(data)}\n\n"
            finally:
                if not task.done():
                    task.cancel()

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    @api.get("/api/traces")
    async def list_traces(limit: int = 25) -> dict[str, Any]:
        traces_file = cfg.output_dir / "traces.jsonl"
        if not traces_file.exists():
            return {"traces": []}
        lines = [ln for ln in traces_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
        selected = lines[-max(1, min(limit, 100)) :]
        traces = [AgentTrace.model_validate_json(ln).model_dump(mode="json") for ln in reversed(selected)]
        return {"traces": traces}

    @api.get("/api/history")
    async def list_history(limit: int = 30) -> dict[str, Any]:
        traces_file = cfg.output_dir / "traces.jsonl"
        if not traces_file.exists():
            return {"source": "empty", "records": []}
        lines = [ln for ln in traces_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
        selected = lines[-max(1, min(limit, 100)) :]
        records: list[dict[str, Any]] = []
        for ln in reversed(selected):
            tr = AgentTrace.model_validate_json(ln)
            rep_data: dict[str, Any] | None = None
            rep_path = cfg.output_dir / f"{tr.trace_id}_report.json"
            if rep_path.exists():
                rep_data = json.loads(rep_path.read_text(encoding="utf-8"))
            records.append(
                {
                    "traceId": tr.trace_id,
                    "goal": tr.goal,
                    "finalStatus": tr.final_status,
                    "plannerBackend": tr.plan.planner_backend,
                    "totalLatencyMs": tr.total_latency_ms,
                    "trace": tr.model_dump(mode="json"),
                    "report": rep_data,
                    "createdAt": tr.created_at.isoformat(),
                }
            )
        return {"source": "fastapi-jsonl", "records": records}

    @api.get("/api/monitoring")
    async def get_monitoring_summary() -> dict[str, Any]:
        eval_file = Path("submission_artifacts/labeled_traces.jsonl")
        if not eval_file.exists():
            eval_file = PROJECT_ROOT / "submission_artifacts" / "labeled_traces.jsonl"

        labeled: list[LabeledEvalTrace] = []
        source_label = "empty"

        if eval_file.exists():
            source_label = "submission_artifacts/labeled_traces.jsonl"
            labeled.extend(
                LabeledEvalTrace.model_validate_json(ln)
                for ln in eval_file.read_text(encoding="utf-8").splitlines()
                if ln.strip()
            )

        traces_file = cfg.output_dir / "traces.jsonl"
        if traces_file.exists():
            detector = TraceAnomalyDetector()
            runtime_count = 0
            for idx, ln in enumerate(traces_file.read_text(encoding="utf-8").splitlines(), start=1):
                if not ln.strip():
                    continue
                runtime_count += 1
                tr = AgentTrace.model_validate_json(ln)
                pred, reasons = detector.predict(tr)
                expected = (
                    "flag_failure_or_recover"
                    if (not tr.guardrail_passed or tr.reflections or tr.final_status != "completed")
                    else "pass"
                )
                labeled.append(
                    LabeledEvalTrace(
                        eval_id=f"live_{idx:03d}",
                        scenario_type="tool_timeout" if tr.reflections else "happy_path",
                        description=tr.goal[:80],
                        input_goal=tr.goal,
                        expected_label=expected,
                        predicted_label=pred,
                        detector_reasons=reasons,
                        trace=tr,
                    )
                )
            if runtime_count > 0:
                source_label = (
                    f"{source_label} + {runtime_count} live runtime trace(s)"
                    if eval_file.exists()
                    else str(traces_file)
                )

        if not labeled:
            empty_report = MonitoringReport(
                total_runs=0,
                completed_runs=0,
                partial_or_blocked_runs=0,
                task_completion_rate=0.0,
                tool_error_rate=0.0,
                self_correction_trigger_count=0,
                self_correction_success_rate=1.0,
                confusion_matrix={"tp": 0, "fp": 0, "tn": 0, "fn": 0},
                precision=0.0,
                recall=0.0,
                f1_score=0.0,
                accuracy=0.0,
                p50_latency_ms=0.0,
                p95_latency_ms=0.0,
                production_readiness_alerts=["No evaluation or runtime traces recorded yet."],
            )
            return {
                "source": "empty",
                "monitoring_report": empty_report.model_dump(mode="json"),
                "labeled_traces": [],
                "recent_errors": monitor.recent_events(30),
            }

        report = build_monitoring_report(labeled)
        return {
            "source": source_label,
            "monitoring_report": report.model_dump(mode="json"),
            "labeled_traces": [
                {
                    "eval_id": item.eval_id,
                    "scenario_type": item.scenario_type,
                    "description": item.description,
                    "expected_label": item.expected_label,
                    "predicted_label": item.predicted_label,
                    "detector_reasons": item.detector_reasons,
                    "final_status": item.trace.final_status,
                    "total_latency_ms": item.trace.total_latency_ms,
                }
                for item in reversed(labeled)
            ],
            "recent_errors": monitor.recent_events(30),
        }

    @api.get("/api/monitoring/errors")
    async def get_recent_errors() -> dict[str, Any]:
        return {"events": monitor.recent_events(40)}

    @api.get("/api/monitoring/stream")
    async def stream_monitoring() -> StreamingResponse:
        async def sse_gen() -> AsyncGenerator[str, None]:
            async for msg in monitor.subscribe():
                yield f"event: {msg['type']}\ndata: {json.dumps(msg['data'])}\n\n"

        return StreamingResponse(sse_gen(), media_type="text/event-stream")

    @api.post("/api/diagnostics/scan")
    async def run_diagnostics() -> dict[str, Any]:
        return await run_project_diagnostics(cfg, monitor, frontend_dist_dir)

    @api.post("/api/evals/run")
    async def trigger_eval(req: EvalRunRequest) -> dict[str, Any]:
        try:
            out_dir = PROJECT_ROOT / "submission_artifacts"
            labeled, report, _ = await run_evaluation_suite(
                out_dir=out_dir,
                settings=cfg,
                live=req.live,
            )
        except Exception as exc:
            monitor.record("error", "eval_suite", "Synthetic eval run failed", str(exc))
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        return {
            "monitoring_report": report.model_dump(mode="json"),
            "labeled_traces": [
                {
                    "eval_id": item.eval_id,
                    "scenario_type": item.scenario_type,
                    "description": item.description,
                    "expected_label": item.expected_label,
                    "predicted_label": item.predicted_label,
                    "detector_reasons": item.detector_reasons,
                    "final_status": item.trace.final_status,
                    "total_latency_ms": item.trace.total_latency_ms,
                }
                for item in labeled
            ],
        }

    @api.get("/")
    async def serve_spa_root() -> Any:
        index_html = frontend_dist_dir / "index.html"
        if index_html.exists():
            return FileResponse(index_html)
        return {
            "service": "SwasthSathi Unified Platform",
            "status": "ok",
            "note": "Build frontend/dist via `npm.cmd run build` to serve React UI at /.",
            "endpoints": ["/docs", "/health", "/api/health", "/api/monitoring", "/api/diagnostics/scan"],
        }

    @api.get("/{full_path:path}")
    async def serve_spa_assets(full_path: str) -> Any:
        if full_path.startswith("api/") or full_path in {"health", "docs", "openapi.json", "redoc"}:
            raise HTTPException(status_code=404, detail="Endpoint not found")
        candidate = (frontend_dist_dir / full_path).resolve()
        if (
            frontend_dist_dir.exists()
            and candidate.is_file()
            and str(candidate).startswith(str(frontend_dist_dir.resolve()))
        ):
            return FileResponse(candidate)
        index_html = frontend_dist_dir / "index.html"
        if index_html.exists():
            return FileResponse(index_html)
        raise HTTPException(status_code=404, detail="Not Found")

    return api


app = create_app()


def main() -> None:
    """CLI entrypoint to run the unified SwasthSathi FastAPI + React TypeScript app."""
    uvicorn.run("swasthsathi.api.server:app", host="127.0.0.1", port=8000, reload=False)
