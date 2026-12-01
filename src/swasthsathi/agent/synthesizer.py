"""Structured report synthesizer compiling verified tool outputs and audit trail."""

from __future__ import annotations

import logging
import uuid

from swasthsathi.llm.base import LLMClient
from swasthsathi.schemas.plan import StepStatus
from swasthsathi.schemas.report import Citation, FinalHealthReport, ReportSection
from swasthsathi.schemas.trace import AgentTrace, ToolCallRecord

logger = logging.getLogger(__name__)


class Synthesizer:
    """Produces a structured, cited FinalHealthReport from an execution trace."""

    def __init__(self, llm_client: LLMClient) -> None:
        self.llm_client = llm_client

    async def synthesize(self, trace: AgentTrace) -> tuple[FinalHealthReport, int]:
        citations: list[Citation] = []
        sections: list[ReportSection] = []

        # Map latest successful call per step_id
        latest_success: dict[str, ToolCallRecord] = {}
        for call in trace.tool_calls:
            if call.result.success:
                latest_success[call.step_id] = call

        for step in trace.plan.steps:
            rec = latest_success.get(step.step_id)
            if rec is None:
                sections.append(
                    ReportSection(
                        heading=f"Step {step.order}: {step.description}",
                        summary="This step could not be completed after recovery attempts.",
                        key_points=[
                            f"Primary tool '{step.tool_name}' did not succeed.",
                            "See self-correction log and limitations for details.",
                        ],
                        supporting_tool=step.tool_name,
                        status="failed",
                    )
                )
                continue

            section, step_citations = self._format_tool_section(step.order, rec)
            sections.append(section)
            citations.extend(step_citations)

        narrative = self._build_execution_narrative(trace)
        limitations = list(trace.plan.assumptions)
        if trace.final_status != "completed":
            limitations.append(
                f"Run ended with status '{trace.final_status}'; some sub-tasks experienced "
                "partial or blocked execution."
            )
        if not citations:
            limitations.append("No external citations were retrieved during this run.")

        # Optional LLM polish for executive summary when API key is available
        exec_summary, tokens = await self._build_executive_summary(trace, sections)

        report = FinalHealthReport(
            report_id=f"rep_{uuid.uuid4().hex[:8]}",
            goal=trace.goal,
            executive_summary=exec_summary,
            findings=sections,
            execution_narrative=narrative,
            self_corrections_made=list(trace.reflections),
            citations=citations,
            limitations_and_assumptions=limitations,
            metadata={
                "trace_id": trace.trace_id,
                "final_status": trace.final_status,
                "total_latency_ms": round(trace.total_latency_ms, 2),
                "tools_invoked": sorted({c.tool_name for c in trace.tool_calls}),
                "planner_backend": trace.plan.planner_backend,
            },
        )
        return report, tokens

    async def _build_executive_summary(
        self, trace: AgentTrace, sections: list[ReportSection]
    ) -> tuple[str, int]:
        if self.llm_client.backend_name != "rule_based" and sections:
            try:
                system_prompt = (
                    "You are SwasthSathi's clinical evidence synthesizer. Summarize ONLY the verified "
                    "findings provided in JSON. Never invent numbers, PMIDs, or drug claims. "
                    "Return JSON: {\"executive_summary\": \"...\"}."
                )
                user_prompt = (
                    f"Goal: {trace.goal}\n"
                    f"Status: {trace.final_status}\n"
                    f"Verified Findings: {[s.model_dump() for s in sections]}"
                )
                payload, tokens = await self.llm_client.generate_json(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    task_type="synthesize",
                )
                summary = str(payload.get("executive_summary", "")).strip()
                if summary:
                    return summary, tokens
            except Exception as exc:  # noqa: BLE001
                logger.warning("LLM summary fallback engaged: %s", exc)

        succeeded = sum(
            1 for s in trace.plan.steps if s.status in {StepStatus.SUCCEEDED, StepStatus.RECOVERED}
        )
        total = len(trace.plan.steps)
        recovered = sum(1 for s in trace.plan.steps if s.status == StepStatus.RECOVERED)
        summary_parts = [
            f"SwasthSathi executed {succeeded}/{total} planned steps for the goal: \"{trace.goal}\"."
        ]
        if recovered:
            summary_parts.append(
                f"Detected and autonomously recovered from {recovered} tool failure(s) via reflection."
            )
        for sec in sections:
            if sec.status == "verified":
                summary_parts.append(sec.summary)
        return " ".join(summary_parts), 40

    def _format_tool_section(
        self, order: int, rec: ToolCallRecord
    ) -> tuple[ReportSection, list[Citation]]:
        data = rec.result.data if isinstance(rec.result.data, dict) else {}
        citations: list[Citation] = []

        if rec.tool_name == "openfda_drug_lookup":
            drug = data.get("queried_drug", "Medication")
            generics = ", ".join(data.get("generic_names", []) or [str(drug)])
            key_points: list[str] = []
            if data.get("boxed_warning"):
                key_points.append(f"Boxed Warning: {data['boxed_warning']}")
            if data.get("warnings_and_cautions"):
                key_points.append(f"Warnings: {data['warnings_and_cautions']}")
            if data.get("contraindications"):
                key_points.append(f"Contraindications: {data['contraindications']}")
            if data.get("drug_interactions"):
                key_points.append(f"Interactions: {data['drug_interactions']}")
            reactions = data.get("top_reported_adverse_events", [])
            if reactions:
                top_str = ", ".join(f"{r['reaction']} ({r['report_count']})" for r in reactions[:5])
                key_points.append(f"Top FAERS Adverse Events: {top_str}")

            citations.append(
                Citation(
                    source="OpenFDA",
                    reference_id=str(data.get("set_id", "openfda-label")),
                    title_or_summary=f"FDA Drug Label & FAERS summary for {generics}",
                    url=rec.result.source_url,
                )
            )
            return (
                ReportSection(
                    heading=f"Step {order}: FDA Medication Safety Profile ({generics})",
                    summary=f"Retrieved OpenFDA regulatory labeling and adverse event data for {generics}.",
                    key_points=key_points or ["FDA label retrieved with no major warning text extracted."],
                    supporting_tool=rec.tool_name,
                ),
                citations,
            )

        if rec.tool_name == "pubmed_search":
            articles = data.get("articles", [])
            key_points = [
                f"[PMID {a['pmid']}] {a['title']} ({a['journal']}, {a['pubdate']})"
                for a in articles
            ]
            for a in articles:
                citations.append(
                    Citation(
                        source="PubMed",
                        reference_id=f"PMID:{a['pmid']}",
                        title_or_summary=a["title"],
                        url=a.get("url"),
                    )
                )
            return (
                ReportSection(
                    heading=f"Step {order}: Peer-Reviewed PubMed Evidence",
                    summary=f"Found {len(articles)} PubMed article(s) for query '{data.get('query', '')}'.",
                    key_points=key_points or ["No article metadata returned."],
                    supporting_tool=rec.tool_name,
                ),
                citations,
            )

        if rec.tool_name == "clinical_trials_search":
            studies = data.get("studies", [])
            key_points = [
                f"[{s['nct_id']}] {s['title']} — Status: {s['overall_status']}"
                + (f" ({', '.join(s['phases'])})" if s.get("phases") else "")
                for s in studies
            ]
            for s in studies:
                citations.append(
                    Citation(
                        source="ClinicalTrials.gov",
                        reference_id=s["nct_id"],
                        title_or_summary=s["title"],
                        url=s.get("url"),
                    )
                )
            return (
                ReportSection(
                    heading=f"Step {order}: ClinicalTrials.gov Research Landscape",
                    summary=f"Retrieved {len(studies)} clinical trial(s) matching '{data.get('query', '')}'.",
                    key_points=key_points,
                    supporting_tool=rec.tool_name,
                ),
                citations,
            )

        if rec.tool_name == "clinical_calculator":
            metric = data.get("metric", "calculation")
            val_key = next((k for k in ("egfr", "bmi", "crcl", "bsa") if k in data), None)
            val_str = f"{data[val_key]} {data.get('unit', '')}".strip() if val_key else str(data)
            key_points = [f"Computed {metric}: {val_str}"]
            if "interpretation" in data:
                key_points.append(f"Clinical Interpretation: {data['interpretation']}")
            if "category" in data:
                key_points.append(f"Category: {data['category']}")
            if "formula" in data:
                key_points.append(f"Formula: {data['formula']}")
            key_points.append(f"Validated Inputs: {data.get('inputs', {})}")
            citations.append(
                Citation(
                    source="ClinicalCalculator",
                    reference_id=str(metric),
                    title_or_summary=f"Deterministic {metric} calculation ({val_str})",
                    url=rec.result.source_url,
                )
            )
            return (
                ReportSection(
                    heading=f"Step {order}: Deterministic Clinical Calculation ({metric})",
                    summary=f"Computed {metric} = {val_str}.",
                    key_points=key_points,
                    supporting_tool=rec.tool_name,
                ),
                citations,
            )

        return (
            ReportSection(
                heading=f"Step {order}: {rec.tool_name}",
                summary=f"Completed {rec.tool_name}.",
                key_points=[str(data)],
                supporting_tool=rec.tool_name,
            ),
            citations,
        )

    def _build_execution_narrative(self, trace: AgentTrace) -> str:
        lines = [
            (
                f"1. **Planning**: Decomposed the goal into {len(trace.plan.steps)} explicit steps "
                f"using the `{trace.plan.planner_backend}` planner."
            ),
            "2. **Tool Execution**:",
        ]
        for step in trace.plan.steps:
            lines.append(
                f"   - Step {step.order} (`{step.tool_name}`): {step.rationale} "
                f"-> Status: **{step.status.value}**."
            )
        if trace.reflections:
            lines.append("3. **Self-Correction & Recovery**:")
            for ref in trace.reflections:
                lines.append(
                    f"   - `{ref.step_id}` (attempt {ref.attempt}): Encountered `{ref.failure_reason}`. "
                    f"Action: `{ref.recovery_action}` -> resolved={ref.resolved}."
                )
        else:
            lines.append("3. **Self-Correction & Recovery**: No runtime failures occurred; all steps passed on first attempt.")
        return "\n".join(lines)
