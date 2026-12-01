import { History } from "lucide-react";
import type { HistoryRecord } from "../types/swasthsathi";

interface Props {
  records: HistoryRecord[];
  source: string;
  onSelect: (rec: HistoryRecord) => void;
}

export function HistoryView({ records, source, onSelect }: Props) {
  return (
    <div className="panel">
      <div className="controls-row" style={{ marginBottom: 12 }}>
        <h2 style={{ margin: 0 }}>
          <History size={18} />
          Persisted Run History
        </h2>
        <span className="pill">Store: {source}</span>
      </div>
      {records.length === 0 ? (
        <p style={{ color: "var(--muted)" }}>
          No runs recorded yet. Execute a goal in the Agent Console tab.
        </p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Trace ID</th>
              <th>Goal</th>
              <th>Backend</th>
              <th>Status</th>
              <th>Latency</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {records.map((rec) => (
              <tr key={rec.traceId}>
                <td>
                  <code>{rec.traceId}</code>
                </td>
                <td>{rec.goal}</td>
                <td>
                  <code>{rec.plannerBackend}</code>
                </td>
                <td>
                  <span className={`badge ${rec.finalStatus}`}>{rec.finalStatus}</span>
                </td>
                <td>{rec.totalLatencyMs.toFixed(0)} ms</td>
                <td>
                  <button className="secondary-btn" onClick={() => onSelect(rec)}>
                    Inspect
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
