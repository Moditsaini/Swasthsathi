"""Run labeled synthetic evaluation and write monitoring artifacts."""

from __future__ import annotations

from pathlib import Path

from swasthsathi.config import Settings
from swasthsathi.evals.synthetic_generator import generate_labeled_traces
from swasthsathi.monitoring.dashboard import (
    build_monitoring_report,
    render_monitoring_html,
    render_monitoring_markdown,
)
from swasthsathi.schemas.monitoring import LabeledEvalTrace, MonitoringReport


async def run_evaluation_suite(
    out_dir: Path,
    settings: Settings | None = None,
    live: bool = False,
) -> tuple[list[LabeledEvalTrace], MonitoringReport, dict[str, Path]]:
    """Execute synthetic eval suite, compute precision/recall, and export artifacts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    labeled_traces = await generate_labeled_traces(settings=settings, live=live)
    monitoring_report = build_monitoring_report(labeled_traces)

    traces_path = out_dir / "labeled_traces.jsonl"
    with traces_path.open("w", encoding="utf-8") as fh:
        for item in labeled_traces:
            fh.write(item.model_dump_json() + "\n")

    md_path = out_dir / "monitoring_report.md"
    html_path = out_dir / "monitoring_report.html"
    json_path = out_dir / "monitoring_report.json"

    md_path.write_text(render_monitoring_markdown(monitoring_report), encoding="utf-8")
    html_path.write_text(
        render_monitoring_html(monitoring_report, labeled_traces), encoding="utf-8"
    )
    json_path.write_text(monitoring_report.model_dump_json(indent=2), encoding="utf-8")

    return (
        labeled_traces,
        monitoring_report,
        {
            "labeled_traces": traces_path,
            "monitoring_md": md_path,
            "monitoring_html": html_path,
            "monitoring_json": json_path,
        },
    )
