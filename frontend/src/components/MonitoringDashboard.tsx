import { AlertTriangle, BarChart3, CheckCircle2, RefreshCw, ShieldAlert } from "lucide-react";
import type {
  DiagnosticReport,
  ErrorEvent,
  LabeledTraceSummary,
  MonitoringReport,
} from "../types/swasthsathi";

interface Props {
  report: MonitoringReport | null;
  traces: LabeledTraceSummary[];
  source: string;
  loading: boolean;
  liveErrors: ErrorEvent[];
  diagnostics: DiagnosticReport | null;
  diagLoading: boolean;
  sseConnected: boolean;
  onRunEval: (live: boolean) => void;
  onRunDiagnostics: () => void;
}

export function MonitoringDashboard({
  report,
  traces,
  source,
  loading,
  liveErrors,
  diagnostics,
  diagLoading,
  sseConnected,
  onRunEval,
  onRunDiagnostics,
}: Props) {
  if (!report) {
    return (
      <div className="panel">
        <p style={{ color: "var(--muted)" }}>Loading real-time monitoring telemetry...</p>
      </div>
    );
  }

  const cm = report.confusion_matrix;

  return (
    <div>
      <div className="panel">
        <div className="controls-row">
          <div>
            <h2 style={{ marginBottom: 4 }}>
              <ShieldAlert size={18} />
              Real-Time Project Diagnostics &amp; Error Finder
              <span className={`pill ${sseConnected ? "ok" : "warn"}`}>
                SSE Stream: {sseConnected ? "Live" : "Reconnecting"}
              </span>
            </h2>
            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              Probes LLM backend, OpenFDA, PubMed, ClinicalTrials.gov, Calculator, UI bundle, and runtime traces.
            </div>
          </div>
          <button className="primary-btn" disabled={diagLoading} onClick={onRunDiagnostics}>
            <RefreshCw size={14} />
            {diagLoading ? "Scanning Project..." : "Run Live Project Diagnostics"}
          </button>
        </div>

        {diagnostics && (
          <div style={{ marginTop: 14 }}>
            <div style={{ marginBottom: 10, display: "flex", alignItems: "center", gap: 10 }}>
              <strong>Scan Status:</strong>
              <span className={`badge ${diagnostics.status === "healthy" ? "succeeded" : "failed"}`}>
                {diagnostics.status} ({diagnostics.failed_checks} failed)
              </span>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Subsystem</th>
                  <th>Status</th>
                  <th>Latency</th>
                  <th>Diagnostic Output</th>
                </tr>
              </thead>
              <tbody>
                {diagnostics.checks.map((chk) => (
                  <tr key={chk.name}>
                    <td>
                      <code>{chk.name}</code>
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          chk.status === "pass"
                            ? "succeeded"
                            : chk.status === "warn"
                              ? "recovered"
                              : "failed"
                        }`}
                      >
                        {chk.status === "pass" ? (
                          <CheckCircle2 size={11} style={{ marginRight: 4, verticalAlign: "middle" }} />
                        ) : (
                          <AlertTriangle size={11} style={{ marginRight: 4, verticalAlign: "middle" }} />
                        )}
                        {chk.status}
                      </span>
                    </td>
                    <td>{chk.latency_ms.toFixed(1)} ms</td>
                    <td style={{ color: "var(--muted)" }}>{chk.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="panel">
        <h3>Real-Time Error &amp; Anomaly Feed ({liveErrors.length})</h3>
        {liveErrors.length === 0 ? (
          <p style={{ color: "var(--muted)", margin: 0 }}>
            No runtime errors detected yet. Trigger a run or diagnostics scan to stream events here.
          </p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Severity</th>
                <th>Source</th>
                <th>Summary</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {liveErrors.slice(0, 15).map((ev) => (
                <tr key={ev.event_id}>
                  <td style={{ whiteSpace: "nowrap", color: "var(--muted)" }}>
                    {new Date(ev.timestamp).toLocaleTimeString()}
                  </td>
                  <td>
                    <span
                      className={`badge ${
                        ev.severity === "error"
                          ? "failed"
                          : ev.severity === "warning"
                            ? "recovered"
                            : "running"
                      }`}
                    >
                      {ev.severity}
                    </span>
                  </td>
                  <td>
                    <code>{ev.source}</code>
                  </td>
                  <td>{ev.summary}</td>
                  <td style={{ color: "var(--muted)" }}>{ev.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="panel">
        <div className="controls-row">
          <div>
            <h2 style={{ marginBottom: 4 }}>
              <BarChart3 size={18} />
              {report.report_title}
            </h2>
            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              Data source: <code>{source}</code> | Evaluated runs: {report.total_runs}
            </div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              className="secondary-btn"
              disabled={loading}
              onClick={() => onRunEval(false)}
            >
              <RefreshCw size={14} /> Run Synthetic Eval (Offline)
            </button>
            <button className="primary-btn" disabled={loading} onClick={() => onRunEval(true)}>
              <RefreshCw size={14} /> Run Synthetic Eval (Live APIs)
            </button>
          </div>
        </div>
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="label">Precision</div>
          <div className="value">{(report.precision * 100).toFixed(1)}%</div>
        </div>
        <div className="kpi-card">
          <div className="label">Recall</div>
          <div className="value">{(report.recall * 100).toFixed(1)}%</div>
        </div>
        <div className="kpi-card">
          <div className="label">F1 Score</div>
          <div className="value">{(report.f1_score * 100).toFixed(1)}%</div>
        </div>
        <div className="kpi-card">
          <div className="label">Task Completion</div>
          <div className="value">{(report.task_completion_rate * 100).toFixed(1)}%</div>
        </div>
        <div className="kpi-card">
          <div className="label">Self-Correction Rate</div>
          <div className="value">{(report.self_correction_success_rate * 100).toFixed(1)}%</div>
        </div>
        <div className="kpi-card">
          <div className="label">p50 / p95 Latency</div>
          <div className="value" style={{ fontSize: 19 }}>
            {report.p50_latency_ms.toFixed(0)} / {report.p95_latency_ms.toFixed(0)} ms
          </div>
        </div>
      </div>

      <div className="two-col">
        <div className="panel">
          <h3>Confusion Matrix (Positive = Anomaly / Recovery)</h3>
          <table>
            <thead>
              <tr>
                <th></th>
                <th>Predicted Positive</th>
                <th>Predicted Negative</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th>Actual Positive</th>
                <td>TP = {cm.tp}</td>
                <td>FN = {cm.fn}</td>
              </tr>
              <tr>
                <th>Actual Negative</th>
                <td>FP = {cm.fp}</td>
                <td>TN = {cm.tn}</td>
              </tr>
            </tbody>
          </table>
          <ul style={{ marginTop: 12, paddingLeft: 18, fontSize: 13, color: "var(--muted)" }}>
            {report.production_readiness_alerts.map((al, i) => (
              <li key={i}>{al}</li>
            ))}
          </ul>
        </div>

        <div className="panel">
          <h3>Per-Tool Reliability &amp; Latency</h3>
          <table>
            <thead>
              <tr>
                <th>Tool</th>
                <th>Calls</th>
                <th>Success</th>
                <th>Rate</th>
                <th>Avg ms</th>
              </tr>
            </thead>
            <tbody>
              {report.per_tool_metrics.map((tm) => (
                <tr key={tm.tool_name}>
                  <td>
                    <code>{tm.tool_name}</code>
                  </td>
                  <td>{tm.total_calls}</td>
                  <td>{tm.success_calls}</td>
                  <td>{(tm.success_rate * 100).toFixed(1)}%</td>
                  <td>{tm.avg_latency_ms.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {traces.length > 0 && (
        <div className="panel">
          <h3>Evaluated &amp; Live Traces ({traces.length})</h3>
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Scenario</th>
                <th>Status</th>
                <th>Expected</th>
                <th>Predicted</th>
                <th>Detector Reasons</th>
              </tr>
            </thead>
            <tbody>
              {traces.map((t) => (
                <tr key={t.eval_id}>
                  <td>
                    <code>{t.eval_id}</code>
                  </td>
                  <td>{t.scenario_type}</td>
                  <td>
                    <span className={`badge ${t.final_status}`}>{t.final_status}</span>
                  </td>
                  <td>
                    <span className={`badge ${t.expected_label}`}>{t.expected_label}</span>
                  </td>
                  <td>
                    <span className={`badge ${t.predicted_label ?? "pass"}`}>
                      {t.predicted_label ?? "pass"}
                    </span>
                  </td>
                  <td style={{ color: "var(--muted)" }}>
                    {t.detector_reasons.join("; ") || "Clean run"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
