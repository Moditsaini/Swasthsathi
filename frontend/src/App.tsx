import { useEffect, useState } from "react";
import { Activity, BarChart3, History, Play, Stethoscope, Wrench } from "lucide-react";
import {
  fetchHealth,
  fetchHistory,
  fetchMonitoring,
  fetchTools,
  runDiagnosticsScan,
  runEvalSuite,
  streamAgentRun,
  subscribeMonitorStream,
} from "./api/client";
import { ExecutionTimeline } from "./components/ExecutionTimeline";
import { HistoryView } from "./components/HistoryView";
import { MonitoringDashboard } from "./components/MonitoringDashboard";
import { PlanningTraceTable } from "./components/PlanningTraceTable";
import { ReportView } from "./components/ReportView";
import type {
  AgentTrace,
  DiagnosticReport,
  ErrorEvent,
  ExecutionPlan,
  FinalHealthReport,
  HealthStatus,
  HistoryRecord,
  LabeledTraceSummary,
  MonitoringReport,
  PlanStep,
  StreamEvent,
  ToolDescriptor,
} from "./types/swasthsathi";

type TabKey = "console" | "monitoring" | "history" | "tools";

const PRESET_GOALS = [
  {
    label: "Metformin + B12 + eGFR",
    goal: "Research recent clinical evidence on Metformin and Vitamin B12 deficiency, check FDA warnings, and calculate eGFR for a 64 year old male with creatinine 1.4.",
    fault: "",
  },
  {
    label: "Ibuprofen + Induced OpenFDA Fault",
    goal: "Check FDA safety warnings for ibuprofen, find PubMed studies on GI bleeding risk, and find active clinical trials for ibuprofen.",
    fault: "http_500:openfda_drug_lookup:always",
  },
  {
    label: "Type 2 Diabetes Trials",
    goal: "Research recent developments and recruiting clinical trials in type 2 diabetes therapy.",
    fault: "",
  },
];

export function App() {
  const [tab, setTab] = useState<TabKey>("console");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [goal, setGoal] = useState(PRESET_GOALS[0].goal);
  const [simulateFailure, setSimulateFailure] = useState("");
  const [running, setRunning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [plan, setPlan] = useState<ExecutionPlan | null>(null);
  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [trace, setTrace] = useState<AgentTrace | null>(null);
  const [report, setReport] = useState<FinalHealthReport | null>(null);

  const [monitoring, setMonitoring] = useState<MonitoringReport | null>(null);
  const [evalTraces, setEvalTraces] = useState<LabeledTraceSummary[]>([]);
  const [monitoringSource, setMonitoringSource] = useState("loading");
  const [evalLoading, setEvalLoading] = useState(false);

  const [liveErrors, setLiveErrors] = useState<ErrorEvent[]>([]);
  const [sseConnected, setSseConnected] = useState(false);
  const [diagnostics, setDiagnostics] = useState<DiagnosticReport | null>(null);
  const [diagLoading, setDiagLoading] = useState(false);

  const [history, setHistory] = useState<HistoryRecord[]>([]);
  const [historySource, setHistorySource] = useState("loading");
  const [tools, setTools] = useState<ToolDescriptor[]>([]);

  const loadMeta = async () => {
    try {
      const [h, t] = await Promise.all([fetchHealth(), fetchTools()]);
      setHealth(h);
      setTools(t);
    } catch {
      setHealth({ status: "offline" });
    }
  };

  const loadMonitoring = async () => {
    try {
      const m = await fetchMonitoring();
      setMonitoring(m.monitoring_report);
      setEvalTraces(m.labeled_traces);
      setMonitoringSource(m.source);
      if (m.recent_errors) {
        setLiveErrors(m.recent_errors);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load monitoring data");
    }
  };

  const loadHistory = async () => {
    try {
      const h = await fetchHistory();
      setHistory(h.records);
      setHistorySource(h.source);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    void loadMeta();
    void loadMonitoring();
    void loadHistory();

    const unsub = subscribeMonitorStream(
      (initial) => setLiveErrors(initial),
      (ev) => setLiveErrors((prev) => [ev, ...prev].slice(0, 60)),
      () => {
        void loadMonitoring();
        void loadHistory();
      },
      (connected) => setSseConnected(connected)
    );
    return unsub;
  }, []);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!goal.trim()) return;
    setRunning(true);
    setErrorMsg(null);
    setPlan(null);
    setEvents([]);
    setTrace(null);
    setReport(null);

    try {
      const result = await streamAgentRun(goal, simulateFailure || null, (evType, data) => {
        setEvents((prev) => [
          ...prev,
          { type: evType, data, timestamp: new Date().toLocaleTimeString() },
        ]);

        if (evType === "plan_created" && data.plan) {
          setPlan(data.plan as ExecutionPlan);
        } else if (evType === "step_attempt") {
          const sid = String(data.step_id);
          setPlan((prev) =>
            prev
              ? {
                  ...prev,
                  steps: prev.steps.map((s: PlanStep) =>
                    s.step_id === sid ? { ...s, status: "running" } : s
                  ),
                }
              : prev
          );
        } else if (evType === "final_result" && data.trace) {
          const finalTrace = data.trace as AgentTrace;
          setPlan(finalTrace.plan);
        }
      });

      setTrace(result.trace);
      setReport(result.report);
      setPlan(result.trace.plan);
      await Promise.all([loadHistory(), loadMonitoring()]);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Execution failed");
    } finally {
      setRunning(false);
    }
  };

  const handleRunEval = async (live: boolean) => {
    setEvalLoading(true);
    setErrorMsg(null);
    try {
      const res = await runEvalSuite(live);
      setMonitoring(res.monitoring_report);
      setEvalTraces(res.labeled_traces);
      setMonitoringSource(live ? "live-eval" : "offline-eval");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setEvalLoading(false);
    }
  };

  const handleRunDiagnostics = async () => {
    setDiagLoading(true);
    setErrorMsg(null);
    try {
      const res = await runDiagnosticsScan();
      setDiagnostics(res);
      setLiveErrors(res.recent_errors);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Diagnostics scan failed");
    } finally {
      setDiagLoading(false);
    }
  };

  const handleInspectHistory = (rec: HistoryRecord) => {
    setGoal(rec.goal);
    setTrace(rec.trace);
    setPlan(rec.trace.plan);
    setReport(rec.report);
    setEvents([]);
    setTab("console");
  };

  const fastapiOk = health?.fastapi?.status === "ok" || health?.status === "ok";
  const llmLabel = health?.fastapi?.llm_provider
    ? `${health.fastapi.llm_provider} (${health.fastapi.llm_model ?? ""})`
    : "checking";

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon">
            <Stethoscope size={22} />
          </div>
          <div>
            <h1>SwasthSathi</h1>
            <p>Unified React (TypeScript) + FastAPI Agentic AI &amp; Real-Time Monitor</p>
          </div>
        </div>

        <div className="status-pills">
          <span className={`pill ${fastapiOk ? "ok" : "bad"}`}>
            Stack: {fastapiOk ? "React TS + FastAPI" : "Offline"}
          </span>
          <span className={`pill ${sseConnected ? "ok" : "warn"}`}>
            Real-Time Monitor: {sseConnected ? "Live SSE" : "Connecting"} ({liveErrors.length} events)
          </span>
          <span className="pill ok">LLM: {llmLabel}</span>
        </div>
      </header>

      <nav className="nav-tabs">
        <button
          className={`tab-btn ${tab === "console" ? "active" : ""}`}
          onClick={() => setTab("console")}
        >
          <Activity size={16} /> Agent Console
        </button>
        <button
          className={`tab-btn ${tab === "monitoring" ? "active" : ""}`}
          onClick={() => {
            setTab("monitoring");
            void loadMonitoring();
          }}
        >
          <BarChart3 size={16} /> Real-Time Monitoring &amp; Errors ({liveErrors.length})
        </button>
        <button
          className={`tab-btn ${tab === "history" ? "active" : ""}`}
          onClick={() => {
            setTab("history");
            void loadHistory();
          }}
        >
          <History size={16} /> Run History
        </button>
        <button
          className={`tab-btn ${tab === "tools" ? "active" : ""}`}
          onClick={() => setTab("tools")}
        >
          <Wrench size={16} /> Registered Tools ({tools.length})
        </button>
      </nav>

      {errorMsg && (
        <div
          className="panel"
          style={{ borderColor: "var(--danger)", color: "#fecaca", background: "rgba(248,113,113,0.08)" }}
        >
          <strong>Error:</strong> {errorMsg}
        </div>
      )}

      {tab === "console" && (
        <>
          <div className="panel">
            <form className="goal-form" onSubmit={handleRun}>
              <div className="controls-row">
                <strong>Natural-Language Clinical / Medication Goal</strong>
                <div className="presets">
                  {PRESET_GOALS.map((p) => (
                    <button
                      type="button"
                      key={p.label}
                      className="secondary-btn"
                      onClick={() => {
                        setGoal(p.goal);
                        setSimulateFailure(p.fault);
                      }}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
              </div>

              <textarea
                className="goal-textarea"
                value={goal}
                onChange={(e) => setGoal(e.target.value)}
                placeholder="Enter a health research, drug safety, or clinical calculation goal..."
              />

              <div className="controls-row">
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <label style={{ fontSize: 13, color: "var(--muted)" }}>
                    Fault Injection:
                  </label>
                  <select
                    className="select-input"
                    value={simulateFailure}
                    onChange={(e) => setSimulateFailure(e.target.value)}
                  >
                    <option value="">None (Normal Live Execution)</option>
                    <option value="http_500:openfda_drug_lookup:always">
                      HTTP 500 on OpenFDA (Always -&gt; Fallback)
                    </option>
                    <option value="timeout:openfda_drug_lookup">
                      Timeout on OpenFDA (1st Attempt -&gt; Retry)
                    </option>
                    <option value="malformed_json:clinical_trials_search">
                      Malformed JSON on ClinicalTrials
                    </option>
                    <option value="empty_result:pubmed_search:always">
                      Empty Result on PubMed (Always -&gt; Fallback)
                    </option>
                  </select>
                </div>

                <button type="submit" className="primary-btn" disabled={running}>
                  <Play size={15} />
                  {running ? "Executing Plan & Tools..." : "Run SwasthSathi Agent"}
                </button>
              </div>
            </form>
          </div>

          <PlanningTraceTable plan={plan} />
          <ExecutionTimeline events={events} />
          <ReportView trace={trace} report={report} />
        </>
      )}

      {tab === "monitoring" && (
        <MonitoringDashboard
          report={monitoring}
          traces={evalTraces}
          source={monitoringSource}
          loading={evalLoading}
          liveErrors={liveErrors}
          diagnostics={diagnostics}
          diagLoading={diagLoading}
          sseConnected={sseConnected}
          onRunEval={handleRunEval}
          onRunDiagnostics={handleRunDiagnostics}
        />
      )}

      {tab === "history" && (
        <HistoryView records={history} source={historySource} onSelect={handleInspectHistory} />
      )}

      {tab === "tools" && (
        <div className="two-col">
          {tools.map((t) => (
            <div className="panel" key={t.name}>
              <h3>
                <code>{t.name}</code>
              </h3>
              <p style={{ color: "var(--muted)", fontSize: 13.5 }}>{t.description}</p>
              <pre
                style={{
                  background: "#081220",
                  padding: 12,
                  borderRadius: 8,
                  overflowX: "auto",
                  fontSize: 12,
                  color: "#7dd3fc",
                }}
              >
                {JSON.stringify(t.parameters, null, 2)}
              </pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
