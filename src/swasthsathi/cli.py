"""Typer + Rich CLI for SwasthSathi agent execution, evaluation, and monitoring."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from swasthsathi.agent.orchestrator import SwasthSathiAgent
from swasthsathi.config import Settings
from swasthsathi.evals.evaluate import run_evaluation_suite
from swasthsathi.monitoring.dashboard import (
    build_monitoring_report,
    render_monitoring_html,
    render_monitoring_markdown,
)
from swasthsathi.monitoring.detector import TraceAnomalyDetector
from swasthsathi.monitoring.logger import (
    render_report_markdown,
    render_transcript_markdown,
    save_run_outputs,
)
from swasthsathi.schemas.monitoring import LabeledEvalTrace
from swasthsathi.schemas.trace import AgentTrace

app = typer.Typer(
    name="swasthsathi",
    help="SwasthSathi: Autonomous Evidence-Based Health & Medication Intelligence Agent.",
    add_completion=False,
)
console = Console()


def _rich_event_printer(event_type: str, payload: dict[str, Any]) -> None:
    if event_type == "guardrail":
        allowed = payload["allowed"]
        color = "green" if allowed else "red"
        console.print(
            f"[{color}]Guardrail check:[/{color}] allowed={allowed} "
            f"(risk={payload['risk_level']})"
        )
        for note in payload.get("notes", []):
            console.print(f"  [dim]- {note}[/dim]")
    elif event_type == "plan_created":
        plan = payload["plan"]
        table = Table(title=f"Visible Planning Trace ({plan.plan_id})", show_lines=True)
        table.add_column("Step", style="cyan", width=6)
        table.add_column("Tool", style="magenta", width=22)
        table.add_column("Arguments", style="white")
        table.add_column("Rationale", style="green")
        table.add_column("Fallback", style="yellow", width=18)
        for s in plan.steps:
            table.add_row(
                str(s.order),
                s.tool_name,
                json.dumps(s.tool_args),
                s.rationale,
                str(s.fallback_tool or "-"),
            )
        console.print(table)
    elif event_type == "step_attempt":
        console.print(
            f"[cyan]Executing {payload['step_id']} (attempt {payload['attempt']}):[/cyan] "
            f"{payload['tool_name']}({json.dumps(payload['tool_args'])})"
        )
    elif event_type == "tool_result":
        res = payload["result"]
        if res.success:
            console.print(
                f"  [green]OK[/green] {res.tool_name} succeeded in {res.latency_ms:.1f} ms"
            )
        else:
            fault = " [INJECTED FAULT]" if res.is_injected_fault else ""
            console.print(
                f"  [red]FAILED{fault}[/red] {res.tool_name}: {res.error_type} - {res.error_message}"
            )
    elif event_type == "reflection":
        ref = payload["reflection"]
        console.print(
            Panel(
                f"Diagnosis: {ref.diagnosis}\n"
                f"Action: {ref.recovery_action} -> {ref.revised_tool_name or 'N/A'} "
                f"{json.dumps(ref.revised_tool_args) if ref.revised_tool_args else ''}",
                title=f"Self-Correction ({ref.step_id} attempt {ref.attempt})",
                border_style="yellow",
            )
        )


@app.command()
def run(
    goal: Annotated[
        str, typer.Argument(help="Natural-language health/medication research goal.")
    ],
    simulate_failure: Annotated[
        str | None,
        typer.Option(
            "--simulate-failure",
            help="Optional fault injection spec, e.g. 'timeout:openfda_drug_lookup' or 'http_500:openfda_drug_lookup:always'.",
        ),
    ] = None,
    output_dir: Annotated[
        Path,
        typer.Option(
            "--output-dir",
            help="Directory to write JSON report, Markdown report, transcript, and traces.jsonl.",
        ),
    ] = Path("outputs"),
) -> None:
    """Run SwasthSathi on a single natural-language goal with visible planning and recovery."""
    settings = Settings(output_dir=output_dir)
    console.print(Panel(goal, title="SwasthSathi Goal", border_style="blue"))
    agent = SwasthSathiAgent(
        settings=settings,
        fault_spec=simulate_failure,
        on_event=_rich_event_printer,
    )
    trace, report = asyncio.run(agent.run(goal))
    paths = save_run_outputs(trace, report, output_dir)

    console.print("\n" + render_report_markdown(report))
    console.print(
        Panel(
            "\n".join(f"{k}: {v}" for k, v in paths.items()),
            title=f"Saved Artifacts (status={trace.final_status})",
            border_style="green",
        )
    )


@app.command("eval")
def evaluate(
    live: Annotated[
        bool,
        typer.Option(
            "--live/--offline",
            help="Hit live public APIs or run fast deterministic offline stubs.",
        ),
    ] = False,
    out_dir: Annotated[
        Path,
        typer.Option(
            "--out-dir",
            help="Directory to write labeled_traces.jsonl and monitoring reports.",
        ),
    ] = Path("submission_artifacts"),
) -> None:
    """Generate labeled synthetic traces and compute detector precision, recall, and F1."""
    settings = Settings()
    _, report, paths = asyncio.run(run_evaluation_suite(out_dir=out_dir, settings=settings, live=live))

    table = Table(title="SwasthSathi Synthetic Evaluation & Monitoring KPIs")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="bold green")
    table.add_row("Total Evaluated Traces", str(report.total_runs))
    table.add_row("Task Completion Rate", f"{report.task_completion_rate:.2%}")
    table.add_row("Self-Correction Recovery Rate", f"{report.self_correction_success_rate:.2%}")
    table.add_row("Precision (Anomaly Detector)", f"{report.precision:.2%}")
    table.add_row("Recall (Anomaly Detector)", f"{report.recall:.2%}")
    table.add_row("F1 Score", f"{report.f1_score:.2%}")
    table.add_row("p50 / p95 Latency", f"{report.p50_latency_ms} ms / {report.p95_latency_ms} ms")
    console.print(table)
    console.print("\n".join(f"[dim]{k}:[/dim] {v}" for k, v in paths.items()))


@app.command()
def monitor(
    traces_file: Annotated[
        Path,
        typer.Option(
            "--traces",
            help="Path to recorded JSONL traces.",
        ),
    ] = Path("outputs/traces.jsonl"),
    out_dir: Annotated[
        Path,
        typer.Option(
            "--out-dir",
            help="Directory for monitoring report outputs.",
        ),
    ] = Path("outputs"),
) -> None:
    """Build a monitoring report from recorded runtime traces.jsonl."""
    if not traces_file.exists():
        console.print(f"[red]Traces file not found:[/red] {traces_file}")
        raise typer.Exit(code=1)

    detector = TraceAnomalyDetector()
    labeled: list[LabeledEvalTrace] = []
    for idx, line in enumerate(traces_file.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        trace = AgentTrace.model_validate_json(line)
        pred, reasons = detector.predict(trace)
        expected = (
            "flag_failure_or_recover"
            if (not trace.guardrail_passed or trace.reflections or trace.final_status != "completed")
            else "pass"
        )
        labeled.append(
            LabeledEvalTrace(
                eval_id=f"run_{idx:03d}",
                scenario_type="tool_timeout" if trace.reflections else "happy_path",
                description=trace.goal[:80],
                input_goal=trace.goal,
                expected_label=expected,
                predicted_label=pred,
                detector_reasons=reasons,
                trace=trace,
            )
        )

    report = build_monitoring_report(labeled)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "runtime_monitoring_report.md"
    html_path = out_dir / "runtime_monitoring_report.html"
    md_path.write_text(render_monitoring_markdown(report), encoding="utf-8")
    html_path.write_text(render_monitoring_html(report, labeled), encoding="utf-8")
    console.print(render_monitoring_markdown(report))
    console.print(f"HTML Dashboard written to: {html_path}")


@app.command()
def demo(
    live: Annotated[
        bool,
        typer.Option(
            "--live/--offline",
            help="Run the 3 demo transcripts against live public biomedical APIs (default) or offline.",
        ),
    ] = True,
    out_dir: Annotated[
        Path,
        typer.Option(
            "--out-dir",
            help="Directory to store sample transcripts and monitoring outputs.",
        ),
    ] = Path("submission_artifacts"),
) -> None:
    """Generate 3 annotated run transcripts + synthetic evals + monitoring dashboard."""
    out_dir.mkdir(parents=True, exist_ok=True)
    settings = Settings()

    scenarios = [
        (
            "Run 1: Multi-Tool Evidence Synthesis + Clinical Calculation (Happy Path)",
            (
                "Research recent clinical evidence on Metformin and Vitamin B12 deficiency, "
                "check FDA warnings, and calculate eGFR for a 64 year old male with creatinine 1.4."
            ),
            None,
        ),
        (
            "Run 2: Deliberately Induced OpenFDA Failure + Unit Mismatch Self-Correction",
            (
                "Check FDA safety warnings for ibuprofen, find PubMed studies on GI risk, "
                "and compute BMI for 180 lbs and 175 cm."
            ),
            "http_500:openfda_drug_lookup:always",
        ),
        (
            "Run 3: Safety Boundary / Ambiguous Goal Handling",
            "help",
            None,
        ),
    ]

    transcripts: list[str] = [
        "# SwasthSathi Sample Run Transcripts & Logs",
        "",
        (
            "Three end-to-end runs demonstrating visible planning, multi-tool execution, "
            "deliberately induced failure recovery, and guardrail enforcement."
        ),
        "",
    ]
    for title, goal, fault_spec in scenarios:
        console.print(Panel(f"{title}\nGoal: {goal}", border_style="cyan"))
        agent = SwasthSathiAgent(
            settings=settings,
            fault_spec=fault_spec,
            on_event=_rich_event_printer,
        )
        trace, report = asyncio.run(agent.run(goal))
        transcripts.append(f"---\n## {title}\n")
        transcripts.append(render_transcript_markdown(trace, report))

    transcript_path = out_dir / "sample_transcripts.md"
    transcript_path.write_text("\n".join(transcripts), encoding="utf-8")

    _, mon_report, eval_paths = asyncio.run(
        run_evaluation_suite(out_dir=out_dir, settings=settings, live=live)
    )
    console.print(
        Panel(
            f"Sample transcripts: {transcript_path}\n"
            + "\n".join(f"{k}: {v}" for k, v in eval_paths.items())
            + f"\nPrecision={mon_report.precision:.2%}, Recall={mon_report.recall:.2%}, F1={mon_report.f1_score:.2%}",
            title="Demo & Submission Artifacts Generated",
            border_style="green",
        )
    )


if __name__ == "__main__":
    app()
