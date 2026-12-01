import { ExternalLink, FileText, ShieldAlert } from "lucide-react";
import type { AgentTrace, FinalHealthReport } from "../types/swasthsathi";

interface Props {
  trace: AgentTrace | null;
  report: FinalHealthReport | null;
}

export function ReportView({ trace, report }: Props) {
  if (!report) return null;

  return (
    <div className="panel">
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 10,
          marginBottom: 12,
        }}
      >
        <h2 style={{ margin: 0 }}>
          <FileText size={18} />
          Structured Report <code>{report.report_id}</code>
        </h2>
        {trace && (
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <span className={`badge ${trace.final_status}`}>{trace.final_status}</span>
            <span className="pill">{trace.total_latency_ms.toFixed(0)} ms</span>
            <span className="pill">{trace.estimated_tokens} est. tokens</span>
          </div>
        )}
      </div>

      <p style={{ lineHeight: 1.6, marginTop: 4 }}>{report.executive_summary}</p>

      {report.findings.length > 0 && (
        <div className="two-col" style={{ marginTop: 14 }}>
          {report.findings.map((sec, idx) => (
            <div
              key={`${sec.heading}-${idx}`}
              style={{
                background: "var(--surface-alt)",
                border: "1px solid var(--border)",
                borderRadius: 12,
                padding: "14px 16px",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: 8,
                  alignItems: "center",
                }}
              >
                <strong style={{ fontSize: 14 }}>{sec.heading}</strong>
                <span className={`badge ${sec.status}`}>{sec.status}</span>
              </div>
              <p style={{ fontSize: 13, color: "var(--muted)", margin: "6px 0 8px" }}>
                {sec.summary}
              </p>
              <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, lineHeight: 1.5 }}>
                {sec.key_points.map((pt, i) => (
                  <li key={i}>{pt}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}

      {report.self_corrections_made.length > 0 && (
        <div style={{ marginTop: 16 }}>
          <h3>Self-Corrections &amp; Recovery Audit</h3>
          <table>
            <thead>
              <tr>
                <th>Step</th>
                <th>Failure Reason</th>
                <th>Diagnosis</th>
                <th>Action</th>
                <th>Resolved</th>
              </tr>
            </thead>
            <tbody>
              {report.self_corrections_made.map((ref, i) => (
                <tr key={i}>
                  <td>
                    <code>{ref.step_id}</code> (#{ref.attempt})
                  </td>
                  <td>{ref.failure_reason}</td>
                  <td>{ref.diagnosis}</td>
                  <td>
                    <code>{ref.recovery_action}</code>
                  </td>
                  <td>
                    <span className={`badge ${ref.resolved ? "succeeded" : "failed"}`}>
                      {ref.resolved ? "Yes" : "No"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {report.citations.length > 0 && (
        <div style={{ marginTop: 16 }}>
          <h3>Verified Citations ({report.citations.length})</h3>
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, lineHeight: 1.7 }}>
            {report.citations.map((cit, idx) => (
              <li key={idx}>
                <strong>
                  [{cit.source}] {cit.reference_id}
                </strong>
                : {cit.title_or_summary}{" "}
                {cit.url && cit.url.startsWith("http") && (
                  <a
                    href={cit.url}
                    target="_blank"
                    rel="noreferrer"
                    style={{ color: "var(--accent-blue)", display: "inline-flex", gap: 4 }}
                  >
                    source <ExternalLink size={12} />
                  </a>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="disclaimer">
        <strong style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
          <ShieldAlert size={15} /> Medical Safety Notice:
        </strong>{" "}
        {report.medical_disclaimer}
      </div>
    </div>
  );
}
