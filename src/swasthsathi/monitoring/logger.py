"""Trace persistence and human-readable transcript/report renderers."""

from __future__ import annotations

import json
from pathlib import Path

from swasthsathi.schemas.report import FinalHealthReport
from swasthsathi.schemas.trace import AgentTrace


def render_report_markdown(report: FinalHealthReport) -> str:
    """Format FinalHealthReport as structured Markdown."""
    lines = [
        f"# SwasthSathi Report (`{report.report_id}`)",
        "",
        f"**Goal:** {report.goal}",
        f"**Generated At (UTC):** {report.generated_at.isoformat()}",
        "",
        "## Executive Summary",
        report.executive_summary,
        "",
        "## Key Findings",
    ]
    for sec in report.findings:
        lines.append(f"### {sec.heading} [{sec.status.upper()}]")
        lines.append(sec.summary)
        for pt in sec.key_points:
            lines.append(f"- {pt}")
        lines.append("")

    lines.extend(
        [
            "## What the Agent Did & Why (Execution Narrative)",
            report.execution_narrative,
            "",
        ]
    )

    if report.self_corrections_made:
        lines.append("## Self-Corrections & Failure Recovery")
        for ref in report.self_corrections_made:
            lines.append(
                f"- **{ref.step_id} (attempt {ref.attempt})**: `{ref.failure_reason}` -> "
                f"Diagnosis: {ref.diagnosis} | Action: `{ref.recovery_action}` | "
                f"Resolved: `{ref.resolved}`"
            )
        lines.append("")

    lines.append("## Citations")
    if report.citations:
        for cit in report.citations:
            url_part = f" ({cit.url})" if cit.url else ""
            lines.append(f"- **[{cit.source}] {cit.reference_id}**: {cit.title_or_summary}{url_part}")
    else:
        lines.append("- No external citations were collected.")
    lines.append("")

    lines.append("## Assumptions & Limitations")
    for item in report.limitations_and_assumptions:
        lines.append(f"- {item}")
    lines.append("")
    lines.extend(["---", f"> {report.medical_disclaimer}", ""])
    return "\n".join(lines)


def render_transcript_markdown(trace: AgentTrace, report: FinalHealthReport) -> str:
    """Format a complete chronological execution transcript (Plan -> Tools -> Reflection -> Output)."""
    lines = [
        f"# Execution Transcript (`{trace.trace_id}`)",
        "",
        f"- **Goal:** {trace.goal}",
        f"- **Final Status:** `{trace.final_status}`",
        f"- **Total Latency:** `{trace.total_latency_ms:.2f} ms`",
        f"- **Guardrail Passed:** `{trace.guardrail_passed}`",
        "",
        "## 1. Visible Planning Trace",
        f"- **Planner Backend:** `{trace.plan.planner_backend}`",
        f"- **Domain Intent:** `{trace.plan.domain_intent}`",
        "- **Planned Steps:**",
    ]
    for step in trace.plan.steps:
        lines.append(
            f"  {step.order}. `{step.step_id}` -> **{step.tool_name}**(`{json.dumps(step.tool_args)}`)"
            f" — *{step.rationale}* (Fallback: `{step.fallback_tool}`)"
        )
    if not trace.plan.steps:
        lines.append("  *(No steps planned — blocked at input guardrail.)*")

    lines.extend(["", "## 2. Step-by-Step Tool Execution & Self-Correction"])
    ref_by_step_attempt = {(r.step_id, r.attempt): r for r in trace.reflections}
    for call in trace.tool_calls:
        status = "SUCCESS" if call.result.success else f"FAILED ({call.result.error_type})"
        fault_tag = " [INJECTED FAULT]" if call.result.is_injected_fault else ""
        lines.append(
            f"- **`{call.step_id}` Attempt {call.attempt}** | `{call.tool_name}`"
            f"({json.dumps(call.tool_args)}) -> **{status}**{fault_tag} "
            f"({call.result.latency_ms:.1f} ms)"
        )
        if not call.result.success:
            lines.append(f"  - Error: `{call.result.error_message}`")
            if ref := ref_by_step_attempt.get((call.step_id, call.attempt)):
                lines.append(
                    f"  - **Reflection**: {ref.diagnosis} -> Action: `{ref.recovery_action}`"
                    + (
                        f" (`{ref.revised_tool_name}` with `{json.dumps(ref.revised_tool_args)}`)"
                        if ref.revised_tool_name
                        else ""
                    )
                )

    lines.extend(["", "## 3. Final Structured Output", render_report_markdown(report)])
    return "\n".join(lines)


def save_run_outputs(
    trace: AgentTrace,
    report: FinalHealthReport,
    output_dir: Path,
) -> dict[str, Path]:
    """Persist report JSON, report MD, transcript MD, and append trace JSONL."""
    output_dir.mkdir(parents=True, exist_ok=True)
    report_json_path = output_dir / f"{trace.trace_id}_report.json"
    report_md_path = output_dir / f"{trace.trace_id}_report.md"
    transcript_md_path = output_dir / f"{trace.trace_id}_transcript.md"
    traces_jsonl_path = output_dir / "traces.jsonl"

    trace.report_path_json = str(report_json_path)
    trace.report_path_md = str(report_md_path)

    report_json_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    report_md_path.write_text(render_report_markdown(report), encoding="utf-8")
    transcript_md_path.write_text(render_transcript_markdown(trace, report), encoding="utf-8")
    with traces_jsonl_path.open("a", encoding="utf-8") as fh:
        fh.write(trace.model_dump_json() + "\n")

    return {
        "report_json": report_json_path,
        "report_md": report_md_path,
        "transcript_md": transcript_md_path,
        "traces_jsonl": traces_jsonl_path,
    }
