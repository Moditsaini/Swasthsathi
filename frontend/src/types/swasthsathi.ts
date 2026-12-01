export type StepStatus =
  | "pending"
  | "running"
  | "succeeded"
  | "failed"
  | "recovered"
  | "skipped";

export interface PlanStep {
  step_id: string;
  order: number;
  description: string;
  tool_name: string;
  tool_args: Record<string, unknown>;
  rationale: string;
  fallback_tool: string | null;
  status: StepStatus;
}

export interface ExecutionPlan {
  plan_id: string;
  goal: string;
  domain_intent: string;
  assumptions: string[];
  steps: PlanStep[];
  planner_backend: string;
  created_at: string;
}

export interface ToolResult {
  tool_name: string;
  success: boolean;
  data?: unknown;
  error_type?: string | null;
  error_message?: string | null;
  latency_ms: number;
  source_url?: string | null;
  is_injected_fault?: boolean;
}

export interface ReflectionEvent {
  step_id: string;
  attempt: number;
  failure_reason: string;
  diagnosis: string;
  recovery_action: "retry" | "rephrase_args" | "fallback_tool" | "abort_step";
  revised_tool_name?: string | null;
  revised_tool_args?: Record<string, unknown> | null;
  resolved: boolean;
}

export interface ToolCallRecord {
  step_id: string;
  attempt: number;
  tool_name: string;
  tool_args: Record<string, unknown>;
  result: ToolResult;
  timestamp: string;
}

export interface AgentTrace {
  trace_id: string;
  goal: string;
  guardrail_passed: boolean;
  guardrail_notes: string[];
  plan: ExecutionPlan;
  tool_calls: ToolCallRecord[];
  reflections: ReflectionEvent[];
  total_latency_ms: number;
  estimated_tokens: number;
  final_status: "completed" | "partial_success" | "blocked" | "failed";
  created_at: string;
}

export interface Citation {
  source: string;
  reference_id: string;
  title_or_summary: string;
  url?: string | null;
}

export interface ReportSection {
  heading: string;
  summary: string;
  key_points: string[];
  supporting_tool: string;
  status: string;
}

export interface FinalHealthReport {
  report_id: string;
  goal: string;
  executive_summary: string;
  findings: ReportSection[];
  execution_narrative: string;
  self_corrections_made: ReflectionEvent[];
  citations: Citation[];
  limitations_and_assumptions: string[];
  medical_disclaimer: string;
  metadata: Record<string, unknown>;
  generated_at: string;
}

export interface ToolDescriptor {
  name: string;
  description: string;
  parameters: Record<string, unknown>;
}

export interface ToolMetric {
  tool_name: string;
  total_calls: number;
  success_calls: number;
  failed_calls: number;
  success_rate: number;
  avg_latency_ms: number;
}

export interface MonitoringReport {
  report_title: string;
  window_end: string;
  total_runs: number;
  completed_runs: number;
  partial_or_blocked_runs: number;
  task_completion_rate: number;
  tool_error_rate: number;
  self_correction_trigger_count: number;
  self_correction_success_rate: number;
  confusion_matrix: { tp: number; fp: number; tn: number; fn: number };
  precision: number;
  recall: number;
  f1_score: number;
  accuracy: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  per_tool_metrics: ToolMetric[];
  production_readiness_alerts: string[];
}

export interface LabeledTraceSummary {
  eval_id: string;
  scenario_type: string;
  description: string;
  expected_label: string;
  predicted_label: string | null;
  detector_reasons: string[];
  final_status: string;
  total_latency_ms: number;
}

export interface HistoryRecord {
  traceId: string;
  goal: string;
  finalStatus: string;
  plannerBackend: string;
  totalLatencyMs: number;
  simulateFailure?: string | null;
  trace: AgentTrace;
  report: FinalHealthReport | null;
  createdAt: string;
}

export interface HealthStatus {
  status: string;
  stack?: string;
  fastapi?: {
    status: string;
    llm_provider?: string;
    llm_model?: string;
    tools_count?: number;
    error_events_count?: number;
  };
}

export interface ErrorEvent {
  event_id: string;
  timestamp: string;
  severity: "error" | "warning" | "info";
  source: string;
  summary: string;
  detail: string;
  trace_id?: string | null;
}

export interface DiagnosticCheck {
  name: string;
  status: "pass" | "fail" | "warn";
  latency_ms: number;
  message: string;
}

export interface DiagnosticReport {
  status: "healthy" | "issues_detected";
  failed_checks: number;
  checks: DiagnosticCheck[];
  recent_errors: ErrorEvent[];
}

export interface StreamEvent {
  type: string;
  data: Record<string, unknown>;
  timestamp: string;
}
