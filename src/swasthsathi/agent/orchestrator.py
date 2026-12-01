"""Main Plan-Execute-Reflect-Verify orchestrator for SwasthSathi."""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Callable
from copy import deepcopy
from typing import Any

from swasthsathi.agent.guardrails import SafetyGuardrail
from swasthsathi.agent.planner import Planner
from swasthsathi.agent.reflector import Reflector
from swasthsathi.agent.synthesizer import Synthesizer
from swasthsathi.config import Settings
from swasthsathi.llm.base import LLMClient
from swasthsathi.llm.providers import create_llm_client
from swasthsathi.schemas.plan import ExecutionPlan, PlanStep, StepStatus
from swasthsathi.schemas.report import FinalHealthReport
from swasthsathi.schemas.trace import AgentTrace, ToolCallRecord
from swasthsathi.tools.registry import FaultInjector, ToolRegistry

EventCallback = Callable[[str, dict[str, Any]], None]


class SwasthSathiAgent:
    """Autonomous multi-step health & medication intelligence agent."""

    def __init__(
        self,
        settings: Settings | None = None,
        llm_client: LLMClient | None = None,
        registry: ToolRegistry | None = None,
        fault_spec: str | None = None,
        on_event: EventCallback | None = None,
    ) -> None:
        self.settings = settings or Settings()
        self.llm_client = llm_client or create_llm_client(self.settings)
        self.registry = registry or ToolRegistry(
            settings=self.settings,
            fault_injector=FaultInjector(spec=fault_spec),
        )
        self.guardrail = SafetyGuardrail()
        self.planner = Planner(self.llm_client, self.registry.list_descriptors())
        self.reflector = Reflector()
        self.synthesizer = Synthesizer(self.llm_client)
        self.on_event = on_event

    def _emit(self, event_type: str, payload: dict[str, Any]) -> None:
        if self.on_event is not None:
            self.on_event(event_type, payload)

    async def run(self, goal: str) -> tuple[AgentTrace, FinalHealthReport]:
        """Run end-to-end: Guardrail -> Plan -> Execute/Reflect -> Synthesize."""
        run_start = time.perf_counter()
        trace_id = f"trace_{uuid.uuid4().hex[:10]}"
        total_tokens = 0

        # 1. Input safety & scope guardrail
        guard = self.guardrail.evaluate_goal(goal)
        self._emit(
            "guardrail",
            {"allowed": guard.allowed, "risk_level": guard.risk_level, "notes": guard.notes},
        )
        if not guard.allowed:
            blocked_plan = ExecutionPlan(
                plan_id=f"plan_{uuid.uuid4().hex[:8]}",
                goal=goal,
                domain_intent="blocked_by_safety_guardrail",
                assumptions=[guard.blocked_reason or "Blocked by safety guardrail."],
                steps=[],
                planner_backend=self.llm_client.backend_name,
            )
            trace = AgentTrace(
                trace_id=trace_id,
                goal=goal,
                guardrail_passed=False,
                guardrail_notes=guard.notes or [guard.blocked_reason or "Blocked"],
                plan=blocked_plan,
                total_latency_ms=round((time.perf_counter() - run_start) * 1000, 2),
                final_status="blocked",
            )
            report = FinalHealthReport(
                report_id=f"rep_{uuid.uuid4().hex[:8]}",
                goal=goal,
                executive_summary=guard.blocked_reason or "Request blocked by safety guardrail.",
                execution_narrative="Execution halted at input guardrail prior to planning or tool use.",
                limitations_and_assumptions=trace.guardrail_notes,
            )
            return trace, report

        # 2. Visible planning trace
        plan, plan_tokens = await self.planner.create_plan(goal)
        total_tokens += plan_tokens
        self._emit("plan_created", {"plan": plan})

        trace = AgentTrace(
            trace_id=trace_id,
            goal=goal,
            guardrail_passed=True,
            guardrail_notes=guard.notes,
            plan=plan,
        )

        # 3. Step-by-step execution + self-correction loop
        max_attempts = 1 + self.settings.max_retries
        for step in plan.steps:
            await self._execute_step_with_recovery(step, trace, max_attempts)

        # Determine overall final status
        statuses = {s.status for s in plan.steps}
        if statuses and statuses.issubset({StepStatus.SUCCEEDED, StepStatus.RECOVERED}):
            trace.final_status = "completed"
        elif StepStatus.SUCCEEDED in statuses or StepStatus.RECOVERED in statuses:
            trace.final_status = "partial_success"
        else:
            trace.final_status = "failed"

        # 4. Synthesize structured final report
        report, synth_tokens = await self.synthesizer.synthesize(trace)
        total_tokens += synth_tokens
        trace.estimated_tokens = total_tokens
        trace.total_latency_ms = round((time.perf_counter() - run_start) * 1000, 2)
        report.metadata["total_latency_ms"] = trace.total_latency_ms
        report.metadata["estimated_tokens"] = total_tokens

        self._emit("completed", {"trace": trace, "report": report})
        return trace, report

    async def _execute_step_with_recovery(
        self,
        step: PlanStep,
        trace: AgentTrace,
        max_attempts: int,
    ) -> None:
        step.status = StepStatus.RUNNING
        current_tool = step.tool_name
        current_args = deepcopy(step.tool_args)
        had_failure = False

        for attempt in range(1, max_attempts + 1):
            self._emit(
                "step_attempt",
                {
                    "step_id": step.step_id,
                    "order": step.order,
                    "attempt": attempt,
                    "tool_name": current_tool,
                    "tool_args": current_args,
                },
            )
            result = await self.registry.invoke(current_tool, **current_args)
            trace.tool_calls.append(
                ToolCallRecord(
                    step_id=step.step_id,
                    attempt=attempt,
                    tool_name=current_tool,
                    tool_args=deepcopy(current_args),
                    result=result,
                )
            )
            self._emit("tool_result", {"step_id": step.step_id, "attempt": attempt, "result": result})

            if result.success:
                step.status = StepStatus.RECOVERED if had_failure else StepStatus.SUCCEEDED
                if trace.reflections and trace.reflections[-1].step_id == step.step_id:
                    trace.reflections[-1].resolved = True
                return

            had_failure = True
            reflection = self.reflector.reflect(step, current_args, result, attempt)
            trace.reflections.append(reflection)
            self._emit("reflection", {"reflection": reflection})

            if reflection.recovery_action == "abort_step" or attempt >= max_attempts:
                break

            if reflection.recovery_action == "retry":
                await asyncio.sleep(min(0.25 * attempt, 0.75))
            if reflection.revised_tool_name:
                current_tool = reflection.revised_tool_name
            if reflection.revised_tool_args is not None:
                current_args = reflection.revised_tool_args

        step.status = StepStatus.FAILED
