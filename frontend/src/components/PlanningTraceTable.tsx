import { ListChecks } from "lucide-react";
import type { ExecutionPlan } from "../types/swasthsathi";

interface Props {
  plan: ExecutionPlan | null;
}

export function PlanningTraceTable({ plan }: Props) {
  if (!plan) return null;

  return (
    <div className="panel">
      <h2>
        <ListChecks size={18} />
        Visible Planning Trace <code>{plan.plan_id}</code>
        <span className="pill">Backend: {plan.planner_backend}</span>
      </h2>
      {plan.steps.length === 0 ? (
        <p style={{ color: "var(--muted)", margin: 0 }}>
          No steps planned — request was handled at the input safety guardrail.
        </p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Step</th>
              <th>Tool</th>
              <th>Arguments</th>
              <th>Rationale</th>
              <th>Fallback</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {plan.steps.map((step) => (
              <tr key={step.step_id}>
                <td>#{step.order}</td>
                <td>
                  <code>{step.tool_name}</code>
                </td>
                <td>
                  <code>{JSON.stringify(step.tool_args)}</code>
                </td>
                <td>{step.rationale}</td>
                <td>{step.fallback_tool ? <code>{step.fallback_tool}</code> : "-"}</td>
                <td>
                  <span className={`badge ${step.status}`}>{step.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
