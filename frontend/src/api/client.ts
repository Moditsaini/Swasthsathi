import type {
  AgentTrace,
  DiagnosticReport,
  ErrorEvent,
  FinalHealthReport,
  HealthStatus,
  HistoryRecord,
  LabeledTraceSummary,
  MonitoringReport,
  ToolDescriptor,
} from "../types/swasthsathi";

export async function fetchHealth(): Promise<HealthStatus> {
  const resp = await fetch("/api/health");
  if (!resp.ok) throw new Error(`Health check failed (${resp.status})`);
  return (await resp.json()) as HealthStatus;
}

export async function fetchTools(): Promise<ToolDescriptor[]> {
  const resp = await fetch("/api/tools");
  if (!resp.ok) throw new Error(`Failed to fetch tools (${resp.status})`);
  const data = (await resp.json()) as { tools: ToolDescriptor[] };
  return data.tools;
}

export async function fetchMonitoring(): Promise<{
  source: string;
  monitoring_report: MonitoringReport;
  labeled_traces: LabeledTraceSummary[];
  recent_errors?: ErrorEvent[];
}> {
  const resp = await fetch("/api/monitoring");
  if (!resp.ok) throw new Error(`Failed to load monitoring (${resp.status})`);
  return (await resp.json()) as {
    source: string;
    monitoring_report: MonitoringReport;
    labeled_traces: LabeledTraceSummary[];
    recent_errors?: ErrorEvent[];
  };
}

export async function runDiagnosticsScan(): Promise<DiagnosticReport> {
  const resp = await fetch("/api/diagnostics/scan", { method: "POST" });
  if (!resp.ok) throw new Error(`Diagnostics scan failed (${resp.status})`);
  return (await resp.json()) as DiagnosticReport;
}

export function subscribeMonitorStream(
  onSnapshot: (events: ErrorEvent[]) => void,
  onNewError: (ev: ErrorEvent) => void,
  onTraceCompleted: () => void,
  onStatusChange: (connected: boolean) => void
): () => void {
  const es = new EventSource("/api/monitoring/stream");
  es.onopen = () => onStatusChange(true);
  es.onerror = () => onStatusChange(false);

  es.addEventListener("snapshot", (msg) => {
    try {
      const parsed = JSON.parse((msg as MessageEvent<string>).data) as { events?: ErrorEvent[] };
      onSnapshot(parsed.events ?? []);
    } catch {
      // ignore malformed snapshot
    }
  });

  es.addEventListener("monitor_event", (msg) => {
    try {
      const ev = JSON.parse((msg as MessageEvent<string>).data) as ErrorEvent;
      onNewError(ev);
    } catch {
      // ignore
    }
  });

  es.addEventListener("trace_completed", () => {
    onTraceCompleted();
  });

  return () => es.close();
}

export async function runEvalSuite(live: boolean): Promise<{
  monitoring_report: MonitoringReport;
  labeled_traces: LabeledTraceSummary[];
}> {
  const resp = await fetch("/api/evals/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ live }),
  });
  if (!resp.ok) throw new Error(`Eval run failed (${resp.status})`);
  return (await resp.json()) as {
    monitoring_report: MonitoringReport;
    labeled_traces: LabeledTraceSummary[];
  };
}

export async function fetchHistory(): Promise<{ source: string; records: HistoryRecord[] }> {
  const resp = await fetch("/api/history");
  if (!resp.ok) throw new Error(`Failed to load history (${resp.status})`);
  return (await resp.json()) as { source: string; records: HistoryRecord[] };
}

export async function streamAgentRun(
  goal: string,
  simulateFailure: string | null,
  onEvent: (eventType: string, data: Record<string, unknown>) => void
): Promise<{ trace: AgentTrace; report: FinalHealthReport }> {
  const resp = await fetch("/api/agent/run/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      goal,
      simulate_failure: simulateFailure || null,
    }),
  });

  if (!resp.ok || !resp.body) {
    const errText = await resp.text();
    throw new Error(errText || `Stream failed (${resp.status})`);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalResult: { trace: AgentTrace; report: FinalHealthReport } | null = null;

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";

    for (const block of blocks) {
      if (!block.trim()) continue;
      let eventType = "message";
      let dataStr = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) {
          eventType = line.slice(7).trim();
        } else if (line.startsWith("data: ")) {
          dataStr += line.slice(6);
        }
      }
      if (!dataStr) continue;
      const parsed = JSON.parse(dataStr) as Record<string, unknown>;
      onEvent(eventType, parsed);
      if (eventType === "final_result") {
        finalResult = {
          trace: parsed.trace as AgentTrace,
          report: parsed.report as FinalHealthReport,
        };
      }
      if (eventType === "error") {
        throw new Error(String(parsed.message ?? "Agent stream error"));
      }
    }
  }

  if (!finalResult) {
    throw new Error("Stream ended before final_result was received.");
  }
  return finalResult;
}
