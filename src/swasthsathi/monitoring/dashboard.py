"""Monitoring metrics aggregation and Markdown/HTML dashboard generator."""

from __future__ import annotations

import html
from collections import defaultdict
from datetime import UTC, datetime

from swasthsathi.schemas.monitoring import (
    ConfusionMatrix,
    LabeledEvalTrace,
    MonitoringReport,
    ToolMetric,
)


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 2)
    idx = (len(sorted_vals) - 1) * pct
    low = int(idx)
    high = min(low + 1, len(sorted_vals) - 1)
    frac = idx - low
    return round(sorted_vals[low] * (1 - frac) + sorted_vals[high] * frac, 2)


def build_monitoring_report(labeled_traces: list[LabeledEvalTrace]) -> MonitoringReport:
    """Aggregate labeled traces into reliability, latency, and precision/recall metrics."""
    total_runs = len(labeled_traces)
    completed_runs = sum(1 for item in labeled_traces if item.trace.final_status == "completed")
    partial_or_blocked = total_runs - completed_runs

    cm = ConfusionMatrix()
    latencies: list[float] = []
    tool_stats: dict[str, dict[str, float]] = defaultdict(
        lambda: {"total": 0, "success": 0, "failed": 0, "lat_sum": 0.0}
    )

    total_calls = 0
    failed_calls = 0
    total_reflections = 0
    resolved_reflections = 0

    for item in labeled_traces:
        latencies.append(item.trace.total_latency_ms)
        expected_pos = item.expected_label == "flag_failure_or_recover"
        pred_pos = (item.predicted_label or "pass") == "flag_failure_or_recover"
        if expected_pos and pred_pos:
            cm.tp += 1
        elif not expected_pos and pred_pos:
            cm.fp += 1
        elif not expected_pos and not pred_pos:
            cm.tn += 1
        else:
            cm.fn += 1

        for call in item.trace.tool_calls:
            total_calls += 1
            st = tool_stats[call.tool_name]
            st["total"] += 1
            st["lat_sum"] += call.result.latency_ms
            if call.result.success:
                st["success"] += 1
            else:
                st["failed"] += 1
                failed_calls += 1

        for ref in item.trace.reflections:
            total_reflections += 1
            if ref.resolved:
                resolved_reflections += 1

    precision = round(cm.tp / (cm.tp + cm.fp), 4) if (cm.tp + cm.fp) else 0.0
    recall = round(cm.tp / (cm.tp + cm.fn), 4) if (cm.tp + cm.fn) else 0.0
    f1 = (
        round(2 * precision * recall / (precision + recall), 4)
        if (precision + recall)
        else 0.0
    )
    accuracy = round((cm.tp + cm.tn) / total_runs, 4) if total_runs else 0.0

    sorted_lat = sorted(latencies)
    per_tool_metrics = [
        ToolMetric(
            tool_name=name,
            total_calls=int(st["total"]),
            success_calls=int(st["success"]),
            failed_calls=int(st["failed"]),
            success_rate=round(st["success"] / st["total"], 4) if st["total"] else 0.0,
            avg_latency_ms=round(st["lat_sum"] / st["total"], 2) if st["total"] else 0.0,
        )
        for name, st in sorted(tool_stats.items())
    ]

    task_completion_rate = round(completed_runs / total_runs, 4) if total_runs else 0.0
    tool_error_rate = round(failed_calls / total_calls, 4) if total_calls else 0.0
    recovery_rate = (
        round(resolved_reflections / total_reflections, 4) if total_reflections else 1.0
    )

    alerts: list[str] = []
    if recall < 0.90:
        alerts.append(f"Recall ({recall:.2%}) is below 90% production target.")
    if precision < 0.85:
        alerts.append(f"Precision ({precision:.2%}) is below 85% alert-fatigue target.")
    if tool_error_rate > 0.25:
        alerts.append(f"Observed tool error rate ({tool_error_rate:.2%}) reflects injected stress tests.")
    if not alerts:
        alerts.append("All anomaly-detection precision/recall and recovery SLAs are green.")

    now = datetime.now(UTC)
    return MonitoringReport(
        window_start=now,
        window_end=now,
        total_runs=total_runs,
        completed_runs=completed_runs,
        partial_or_blocked_runs=partial_or_blocked,
        task_completion_rate=task_completion_rate,
        tool_error_rate=tool_error_rate,
        self_correction_trigger_count=total_reflections,
        self_correction_success_rate=recovery_rate,
        confusion_matrix=cm,
        precision=precision,
        recall=recall,
        f1_score=f1,
        accuracy=accuracy,
        p50_latency_ms=_percentile(sorted_lat, 0.50),
        p95_latency_ms=_percentile(sorted_lat, 0.95),
        per_tool_metrics=per_tool_metrics,
        production_readiness_alerts=alerts,
    )


def render_monitoring_markdown(report: MonitoringReport) -> str:
    """Render MonitoringReport as Markdown."""
    cm = report.confusion_matrix
    lines = [
        f"# {report.report_title}",
        "",
        f"**Window (UTC):** {report.window_end.isoformat()}",
        "",
        "## Summary KPIs",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Total Evaluated Runs | {report.total_runs} |",
        f"| Task Completion Rate | {report.task_completion_rate:.2%} ({report.completed_runs}/{report.total_runs}) |",
        f"| Tool Error Rate (incl. injected faults) | {report.tool_error_rate:.2%} |",
        f"| Self-Correction Triggers | {report.self_correction_trigger_count} |",
        f"| Self-Correction Recovery Rate | {report.self_correction_success_rate:.2%} |",
        f"| Anomaly Detector Precision | **{report.precision:.2%}** |",
        f"| Anomaly Detector Recall | **{report.recall:.2%}** |",
        f"| Anomaly Detector F1 Score | **{report.f1_score:.2%}** |",
        f"| Accuracy | {report.accuracy:.2%} |",
        f"| p50 / p95 Latency | {report.p50_latency_ms} ms / {report.p95_latency_ms} ms |",
        "",
        "## Confusion Matrix (Positive Class = `flag_failure_or_recover`)",
        "| | Predicted Positive | Predicted Negative |",
        "| :--- | :--- | :--- |",
        f"| **Actual Positive** | TP = {cm.tp} | FN = {cm.fn} |",
        f"| **Actual Negative** | FP = {cm.fp} | TN = {cm.tn} |",
        "",
        "## Per-Tool Reliability & Latency",
        "| Tool | Calls | Successes | Failures | Success Rate | Avg Latency (ms) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for tm in report.per_tool_metrics:
        lines.append(
            f"| `{tm.tool_name}` | {tm.total_calls} | {tm.success_calls} | "
            f"{tm.failed_calls} | {tm.success_rate:.2%} | {tm.avg_latency_ms} |"
        )
    lines.extend(["", "## Production-Readiness Signals"])
    for alert in report.production_readiness_alerts:
        lines.append(f"- {alert}")
    lines.append("")
    return "\n".join(lines)


def render_monitoring_html(
    report: MonitoringReport,
    labeled_traces: list[LabeledEvalTrace],
) -> str:
    """Render a clean self-contained HTML Monitoring Dashboard."""
    cm = report.confusion_matrix
    tool_rows = "\n".join(
        f"<tr><td><code>{html.escape(t.tool_name)}</code></td><td>{t.total_calls}</td>"
        f"<td>{t.success_calls}</td><td>{t.failed_calls}</td>"
        f"<td>{t.success_rate:.1%}</td><td>{t.avg_latency_ms:.1f} ms</td></tr>"
        for t in report.per_tool_metrics
    )
    trace_rows = "\n".join(
        f"<tr>"
        f"<td><code>{html.escape(item.eval_id)}</code></td>"
        f"<td>{html.escape(item.scenario_type)}</td>"
        f"<td>{html.escape(item.trace.final_status)}</td>"
        f"<td><code>{html.escape(item.expected_label)}</code></td>"
        f"<td><code>{html.escape(item.predicted_label or 'pass')}</code></td>"
        f"<td>{'MATCH' if item.expected_label == item.predicted_label else 'MISMATCH'}</td>"
        f"<td>{html.escape('; '.join(item.detector_reasons) or 'Clean run')}</td>"
        f"</tr>"
        for item in labeled_traces
    )
    alerts_html = "".join(f"<li>{html.escape(a)}</li>" for a in report.production_readiness_alerts)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{html.escape(report.report_title)}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 28px; background: #0f172a; color: #e2e8f0; }}
  h1, h2 {{ color: #f8fafc; }}
  .subtitle {{ color: #94a3b8; margin-bottom: 24px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 14px; margin-bottom: 26px; }}
  .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 14px 16px; }}
  .card .label {{ font-size: 12px; color: #94a3b8; text-transform: uppercase; letter-spacing: .04em; }}
  .card .val {{ font-size: 24px; font-weight: 700; margin-top: 6px; color: #38bdf8; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 24px; background: #1e293b; border-radius: 8px; overflow: hidden; }}
  th, td {{ padding: 10px 12px; border-bottom: 1px solid #334155; text-align: left; font-size: 14px; }}
  th {{ background: #0b1220; color: #cbd5e1; }}
  .panel {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; margin-bottom: 22px; }}
  code {{ background: #0b1220; padding: 2px 6px; border-radius: 4px; color: #7dd3fc; }}
</style>
</head>
<body>
  <h1>{html.escape(report.report_title)}</h1>
  <div class="subtitle">Window UTC: {html.escape(report.window_end.isoformat())} | Evaluated Traces: {report.total_runs}</div>

  <div class="grid">
    <div class="card"><div class="label">Precision</div><div class="val">{report.precision:.1%}</div></div>
    <div class="card"><div class="label">Recall</div><div class="val">{report.recall:.1%}</div></div>
    <div class="card"><div class="label">F1 Score</div><div class="val">{report.f1_score:.1%}</div></div>
    <div class="card"><div class="label">Task Completion</div><div class="val">{report.task_completion_rate:.1%}</div></div>
    <div class="card"><div class="label">Self-Correction Rate</div><div class="val">{report.self_correction_success_rate:.1%}</div></div>
    <div class="card"><div class="label">p50 / p95 Latency</div><div class="val">{report.p50_latency_ms:.0f} / {report.p95_latency_ms:.0f} ms</div></div>
  </div>

  <div class="panel">
    <h2>Confusion Matrix (Positive = <code>flag_failure_or_recover</code>)</h2>
    <table>
      <tr><th></th><th>Predicted Positive</th><th>Predicted Negative</th></tr>
      <tr><th>Actual Positive</th><td>TP = {cm.tp}</td><td>FN = {cm.fn}</td></tr>
      <tr><th>Actual Negative</th><td>FP = {cm.fp}</td><td>TN = {cm.tn}</td></tr>
    </table>
  </div>

  <div class="panel">
    <h2>Per-Tool Telemetry</h2>
    <table>
      <tr><th>Tool</th><th>Calls</th><th>Success</th><th>Failed</th><th>Success Rate</th><th>Avg Latency</th></tr>
      {tool_rows}
    </table>
  </div>

  <div class="panel">
    <h2>Production-Readiness Alerts</h2>
    <ul>{alerts_html}</ul>
  </div>

  <div class="panel">
    <h2>Labeled Evaluation Traces</h2>
    <table>
      <tr><th>Eval ID</th><th>Scenario</th><th>Run Status</th><th>Expected</th><th>Predicted</th><th>Result</th><th>Detector Reasons</th></tr>
      {trace_rows}
    </table>
  </div>
</body>
</html>"""
