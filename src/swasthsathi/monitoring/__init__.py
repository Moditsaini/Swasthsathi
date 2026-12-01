"""Telemetry, anomaly detection, and monitoring dashboard utilities."""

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
from swasthsathi.monitoring.realtime import (
    DiagnosticCheck,
    ErrorEvent,
    RealtimeMonitor,
    run_project_diagnostics,
)

__all__ = [
    "DiagnosticCheck",
    "ErrorEvent",
    "RealtimeMonitor",
    "TraceAnomalyDetector",
    "build_monitoring_report",
    "render_monitoring_html",
    "render_monitoring_markdown",
    "render_report_markdown",
    "render_transcript_markdown",
    "run_project_diagnostics",
    "save_run_outputs",
]
