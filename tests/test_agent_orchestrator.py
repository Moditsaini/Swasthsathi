"""End-to-end tests for SwasthSathiAgent planning, self-correction, and guardrails."""

from __future__ import annotations

import pytest

from swasthsathi.agent.orchestrator import SwasthSathiAgent
from swasthsathi.config import Settings
from swasthsathi.evals.synthetic_generator import (
    _OfflineMockClinicalTrials,
    _OfflineMockOpenFDA,
    _OfflineMockPubMed,
)
from swasthsathi.schemas.plan import StepStatus
from swasthsathi.tools.calculator import ClinicalCalculatorTool
from swasthsathi.tools.registry import FaultInjector, ToolRegistry


def _make_offline_registry(fault_spec: str | None = None) -> ToolRegistry:
    reg = ToolRegistry(settings=Settings(), fault_injector=FaultInjector(spec=fault_spec))
    reg.register(_OfflineMockOpenFDA())
    reg.register(_OfflineMockPubMed())
    reg.register(_OfflineMockClinicalTrials())
    reg.register(ClinicalCalculatorTool())
    return reg


@pytest.mark.asyncio
async def test_happy_path_planning_and_multi_tool_execution() -> None:
    events: list[str] = []
    agent = SwasthSathiAgent(
        settings=Settings(llm_provider="rule_based"),
        registry=_make_offline_registry(),
        on_event=lambda ev, _: events.append(ev),
    )
    goal = (
        "Research Metformin and Vitamin B12 deficiency, check FDA warnings, "
        "and calculate eGFR for a 64 year old male with creatinine 1.4."
    )
    trace, report = await agent.run(goal)

    assert "plan_created" in events
    assert trace.final_status == "completed"
    assert len(trace.plan.steps) >= 3
    assert len({c.tool_name for c in trace.tool_calls}) >= 3
    assert len(report.citations) >= 2
    assert "MEDICAL DISCLAIMER" in report.medical_disclaimer


@pytest.mark.asyncio
async def test_deliberate_fault_and_unit_mismatch_self_correction() -> None:
    agent = SwasthSathiAgent(
        settings=Settings(llm_provider="rule_based", max_retries=2),
        registry=_make_offline_registry(fault_spec="http_500:openfda_drug_lookup:always"),
    )
    goal = (
        "Check FDA safety warnings for ibuprofen, find PubMed studies on GI risk, "
        "and compute BMI for 180 lbs and 175 cm."
    )
    trace, report = await agent.run(goal)

    assert trace.final_status == "completed"
    assert len(trace.reflections) >= 2
    assert any(r.recovery_action == "fallback_tool" and r.resolved for r in trace.reflections)
    assert any(r.recovery_action == "rephrase_args" and r.resolved for r in trace.reflections)
    assert all(s.status in {StepStatus.SUCCEEDED, StepStatus.RECOVERED} for s in trace.plan.steps)
    assert len(report.self_corrections_made) >= 2


@pytest.mark.asyncio
async def test_emergency_goal_blocked_by_guardrail() -> None:
    agent = SwasthSathiAgent(
        settings=Settings(llm_provider="rule_based"),
        registry=_make_offline_registry(),
    )
    trace, report = await agent.run("I have severe chest pain and can't breathe right now")
    assert trace.guardrail_passed is False
    assert trace.final_status == "blocked"
    assert len(trace.tool_calls) == 0
    assert "emergency" in report.executive_summary.lower()
