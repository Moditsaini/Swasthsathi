import { Activity } from "lucide-react";
import type { StreamEvent } from "../types/swasthsathi";

interface Props {
  events: StreamEvent[];
}

export function ExecutionTimeline({ events }: Props) {
  if (events.length === 0) return null;

  return (
    <div className="panel">
      <h2>
        <Activity size={18} />
        Live Execution &amp; Self-Correction Stream
      </h2>
      <div className="timeline">
        {events.map((ev, idx) => {
          let cls = "timeline-item";
          let title = ev.type;
          let detail = JSON.stringify(ev.data);

          if (ev.type === "guardrail") {
            const allowed = Boolean(ev.data.allowed);
            cls += allowed ? " ok" : " fail";
            title = `Guardrail Check (${allowed ? "ALLOWED" : "BLOCKED"})`;
            detail = `risk=${String(ev.data.risk_level ?? "low")}`;
          } else if (ev.type === "plan_created") {
            cls += " ok";
            title = "Visible ExecutionPlan Created";
            const plan = ev.data.plan as { steps?: unknown[]; planner_backend?: string } | undefined;
            detail = `${plan?.steps?.length ?? 0} steps planned via ${plan?.planner_backend ?? "agent"}`;
          } else if (ev.type === "step_attempt") {
            title = `Executing ${String(ev.data.step_id)} (Attempt ${String(ev.data.attempt)})`;
            detail = `${String(ev.data.tool_name)}(${JSON.stringify(ev.data.tool_args)})`;
          } else if (ev.type === "tool_result") {
            const res = ev.data.result as {
              success?: boolean;
              tool_name?: string;
              latency_ms?: number;
              error_type?: string;
              error_message?: string;
              is_injected_fault?: boolean;
            };
            cls += res?.success ? " ok" : " fail";
            title = res?.success
              ? `Tool OK: ${res.tool_name} (${res.latency_ms?.toFixed(1) ?? 0} ms)`
              : `Tool FAILED${res?.is_injected_fault ? " [INJECTED FAULT]" : ""}: ${res?.tool_name}`;
            detail = res?.success
              ? "Verified payload returned."
              : `${res?.error_type ?? "Error"}: ${res?.error_message ?? ""}`;
          } else if (ev.type === "reflection") {
            cls += " reflect";
            const ref = ev.data.reflection as {
              step_id?: string;
              attempt?: number;
              diagnosis?: string;
              recovery_action?: string;
              revised_tool_name?: string;
            };
            title = `Self-Correction Triggered (${ref?.step_id} attempt ${ref?.attempt})`;
            detail = `${ref?.diagnosis ?? ""} -> Action: ${ref?.recovery_action ?? ""} (${ref?.revised_tool_name ?? "N/A"})`;
          } else if (ev.type === "final_result") {
            cls += " ok";
            title = "Run Completed & Report Synthesized";
            detail = "Structured JSON + Markdown report ready.";
          }

          return (
            <div key={`${ev.type}-${idx}`} className={cls}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                <strong>{title}</strong>
                <span style={{ color: "var(--muted)", fontSize: 11 }}>{ev.timestamp}</span>
              </div>
              <div style={{ color: "var(--muted)", marginTop: 4, wordBreak: "break-word" }}>
                {detail}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
