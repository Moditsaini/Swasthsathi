"""Visible multi-step planner that decomposes a natural-language goal into tool steps."""

from __future__ import annotations

import re
import uuid
from typing import Any

from swasthsathi.llm.base import LLMClient
from swasthsathi.schemas.plan import ExecutionPlan, PlanStep

KNOWN_DRUGS = [
    "metformin",
    "glucophage",
    "atorvastatin",
    "lipitor",
    "lisinopril",
    "semaglutide",
    "ozempic",
    "ibuprofen",
    "advil",
    "acetaminophen",
    "tylenol",
    "warfarin",
    "aspirin",
    "omeprazole",
    "amoxicillin",
    "insulin",
    "empagliflozin",
    "jardiance",
    "losartan",
]

BRAND_TO_GENERIC = {
    "glucophage": "metformin",
    "lipitor": "atorvastatin",
    "ozempic": "semaglutide",
    "advil": "ibuprofen",
    "tylenol": "acetaminophen",
    "jardiance": "empagliflozin",
}


class Planner:
    """Decomposes a user health/medication goal into an explicit ExecutionPlan."""

    def __init__(self, llm_client: LLMClient, tool_descriptors: list[dict[str, Any]]) -> None:
        self.llm_client = llm_client
        self.tool_descriptors = tool_descriptors

    async def create_plan(self, goal: str) -> tuple[ExecutionPlan, int]:
        """Produce a visible ExecutionPlan before any tool runs."""
        if self.llm_client.backend_name != "rule_based":
            try:
                return await self._plan_with_llm(goal)
            except Exception:  # noqa: BLE001
                # Self-correct planner failure by falling back to deterministic planner
                plan = self._plan_deterministically(goal, fallback_note=True)
                return plan, 0

        plan = self._plan_deterministically(goal, fallback_note=False)
        return plan, max(60, len(goal) // 3)

    async def _plan_with_llm(self, goal: str) -> tuple[ExecutionPlan, int]:
        system_prompt = (
            "You are the planning module of SwasthSathi, an evidence-based biomedical and "
            "clinical-prep AI agent. Decompose the user's goal into 2-4 concrete sequential steps "
            "using ONLY the provided tools.\n"
            "Return valid JSON with keys: domain_intent (string), assumptions (list of strings), "
            "steps (list of objects with order, description, tool_name, tool_args, rationale, fallback_tool)."
        )
        user_prompt = (
            f"User Goal: {goal}\n\n"
            f"Available Tools: {self.tool_descriptors}\n\n"
            "Generate a clear, verifiable execution plan."
        )
        payload, tokens = await self.llm_client.generate_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            task_type="plan",
            context={"goal": goal},
        )
        raw_steps = payload.get("steps", [])
        if not raw_steps:
            raise ValueError("LLM returned empty plan steps")

        default_fallbacks = {
            "openfda_drug_lookup": "pubmed_search",
            "clinical_trials_search": "pubmed_search",
            "pubmed_search": "clinical_trials_search",
        }
        steps: list[PlanStep] = []
        valid_names = {t["name"] for t in self.tool_descriptors}
        for idx, item in enumerate(raw_steps, start=1):
            tool_name = item.get("tool_name", "pubmed_search")
            if tool_name not in valid_names:
                tool_name = "pubmed_search"
            raw_fb = item.get("fallback_tool")
            fallback_tool = (
                raw_fb
                if isinstance(raw_fb, str) and raw_fb in valid_names and raw_fb != tool_name
                else default_fallbacks.get(tool_name)
            )
            steps.append(
                PlanStep(
                    step_id=f"step_{idx}",
                    order=idx,
                    description=str(item.get("description", f"Execute {tool_name}")),
                    tool_name=tool_name,
                    tool_args=dict(item.get("tool_args", {})),
                    rationale=str(item.get("rationale", "Gather supporting evidence.")),
                    fallback_tool=fallback_tool,
                )
            )

        plan = ExecutionPlan(
            plan_id=f"plan_{uuid.uuid4().hex[:8]}",
            goal=goal,
            domain_intent=str(payload.get("domain_intent", "evidence_synthesis")),
            assumptions=list(payload.get("assumptions", [])),
            steps=steps,
            planner_backend=self.llm_client.backend_name,
        )
        return plan, tokens

    def _plan_deterministically(self, goal: str, fallback_note: bool = False) -> ExecutionPlan:
        lowered = goal.lower()
        assumptions = [
            "Using live public biomedical APIs (OpenFDA, PubMed, ClinicalTrials.gov) at inference time.",
            "Outputs are synthesized for clinician preparation and educational review, not diagnosis.",
        ]
        if fallback_note:
            assumptions.append("LLM planner unavailable or invalid JSON; engaged deterministic clinical planner.")

        extracted_drugs = [d for d in KNOWN_DRUGS if re.search(rf"\b{re.escape(d)}\b", lowered)]
        steps: list[PlanStep] = []
        order = 1

        # 1. Drug safety & label lookup if medication is mentioned
        if extracted_drugs:
            primary_drug = extracted_drugs[0]
            steps.append(
                PlanStep(
                    step_id=f"step_{order}",
                    order=order,
                    description=f"Retrieve FDA drug labeling, warnings, and adverse reactions for '{primary_drug}'.",
                    tool_name="openfda_drug_lookup",
                    tool_args={"drug_name": primary_drug, "include_adverse_events": True},
                    rationale=(
                        "Verify official regulatory warnings, contraindications, and top FAERS "
                        "adverse events before synthesizing clinical context."
                    ),
                    fallback_tool="pubmed_search",
                    fallback_args={"query": f"{primary_drug} safety warnings adverse effects", "max_results": 4},
                )
            )
            order += 1

        # 2. Clinical calculator if numeric clinical parameters or calculator keywords are present
        calc_step = self._maybe_build_calculator_step(lowered, order)
        if calc_step is not None:
            steps.append(calc_step)
            order += 1

        # 3. PubMed literature evidence search (almost always relevant)
        pubmed_query = self._extract_pubmed_query(goal, extracted_drugs)
        steps.append(
            PlanStep(
                step_id=f"step_{order}",
                order=order,
                description=f"Search peer-reviewed PubMed literature for: '{pubmed_query}'.",
                tool_name="pubmed_search",
                tool_args={"query": pubmed_query, "max_results": 4},
                rationale="Ground clinical claims in recent peer-reviewed biomedical publications with PMIDs.",
                fallback_tool="clinical_trials_search",
                fallback_args={"condition_or_query": pubmed_query, "status": "ALL", "max_results": 4},
            )
        )
        order += 1

        # 4. ClinicalTrials.gov search if trials/studies/research/diabetes/treatment is mentioned
        wants_trials = any(
            kw in lowered
            for kw in ("trial", "trials", "study", "studies", "research", "treatment", "therapy", "new", "developments")
        )
        if wants_trials or not extracted_drugs:
            trial_query = self._extract_trial_query(goal, extracted_drugs)
            steps.append(
                PlanStep(
                    step_id=f"step_{order}",
                    order=order,
                    description=f"Check ClinicalTrials.gov for active or recent studies on '{trial_query}'.",
                    tool_name="clinical_trials_search",
                    tool_args={"condition_or_query": trial_query, "status": "RECRUITING", "max_results": 3},
                    rationale="Identify ongoing clinical investigations and trial phases relevant to the goal.",
                    fallback_tool="pubmed_search",
                    fallback_args={"query": f"{trial_query} clinical trial", "max_results": 3},
                )
            )
            order += 1

        if len(steps) < 2:
            steps.append(
                PlanStep(
                    step_id=f"step_{order}",
                    order=order,
                    description=f"Search ClinicalTrials.gov for studies related to '{pubmed_query}'.",
                    tool_name="clinical_trials_search",
                    tool_args={"condition_or_query": pubmed_query, "status": "ALL", "max_results": 3},
                    rationale="Ensure multi-source corroboration across at least two independent tools.",
                    fallback_tool="pubmed_search",
                )
            )

        return ExecutionPlan(
            plan_id=f"plan_{uuid.uuid4().hex[:8]}",
            goal=goal,
            domain_intent="medication_and_clinical_evidence_synthesis",
            assumptions=assumptions,
            steps=steps,
            planner_backend="rule_based",
        )

    def _maybe_build_calculator_step(self, lowered: str, order: int) -> PlanStep | None:
        scr_match = re.search(r"creatinine\s*(?:of|is|=|:)?\s*(\d+(?:\.\d+)?)", lowered)
        age_match = re.search(r"(?:age\s*(?:of|is|=|:)?\s*(\d{2,3})|(\d{2,3})\s*(?:yo|y/o|years?\s+old))", lowered)
        weight_kg_match = re.search(r"(\d+(?:\.\d+)?)\s*kg\b", lowered)
        weight_lbs_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lbs?|pounds?)\b", lowered)
        height_cm_match = re.search(r"(\d+(?:\.\d+)?)\s*cm\b", lowered)
        sex = "female" if re.search(r"\b(female|woman)\b", lowered) else "male" if re.search(r"\b(male|man)\b", lowered) else None

        if ("egfr" in lowered or "kidney" in lowered or "renal" in lowered or scr_match) and scr_match:
            scr = float(scr_match.group(1))
            age = float(age_match.group(1) or age_match.group(2)) if age_match else 60.0
            resolved_sex = sex or "male"
            return PlanStep(
                step_id=f"step_{order}",
                order=order,
                description="Calculate CKD-EPI 2021 eGFR from serum creatinine, age, and sex.",
                tool_name="clinical_calculator",
                tool_args={
                    "metric": "egfr_ckd_epi_2021",
                    "creatinine_mg_dl": scr,
                    "age": age,
                    "sex": resolved_sex,
                },
                rationale="Quantify renal filtration rate deterministically to assess renal dosing considerations.",
                fallback_tool=None,
            )

        if ("bmi" in lowered or weight_kg_match or weight_lbs_match) and height_cm_match:
            height_cm = float(height_cm_match.group(1))
            if weight_lbs_match and not weight_kg_match:
                # Pass weight_lbs intentionally if user supplied lbs to demonstrate unit-mismatch detection & self-correction
                lbs = float(weight_lbs_match.group(1))
                return PlanStep(
                    step_id=f"step_{order}",
                    order=order,
                    description="Compute BMI from patient weight and height.",
                    tool_name="clinical_calculator",
                    tool_args={"metric": "bmi", "weight_lbs": lbs, "height_cm": height_cm},
                    rationale="Compute deterministic BMI baseline using metric clinical calculator.",
                    fallback_tool=None,
                )
            if weight_kg_match:
                return PlanStep(
                    step_id=f"step_{order}",
                    order=order,
                    description="Compute BMI from weight (kg) and height (cm).",
                    tool_name="clinical_calculator",
                    tool_args={
                        "metric": "bmi",
                        "weight_kg": float(weight_kg_match.group(1)),
                        "height_cm": height_cm,
                    },
                    rationale="Compute deterministic BMI baseline.",
                    fallback_tool=None,
                )

        return None

    def _extract_pubmed_query(self, goal: str, drugs: list[str]) -> str:
        stop_words = {
            "research", "and", "summarize", "the", "top", "recent", "clinical", "evidence",
            "on", "for", "check", "fda", "safety", "warnings", "recalls", "calculate",
            "generate", "a", "structured", "brief", "report", "with", "in", "of", "to",
            "what", "are", "is", "about", "given", "patient", "taking", "compare",
            "treatments", "developments", "last", "week", "from", "me", "please",
        }
        tokens = re.findall(r"[a-zA-Z0-9\-]+", goal.lower())
        keywords = [t for t in tokens if t not in stop_words and not t.isdigit() and len(t) > 2]
        # Keep top 5 informative terms while prioritizing any extracted drug name
        ordered: list[str] = []
        for d in drugs:
            canonical = BRAND_TO_GENERIC.get(d, d)
            if canonical not in ordered:
                ordered.append(canonical)
        for kw in keywords:
            if kw not in ordered:
                ordered.append(kw)
            if len(ordered) >= 5:
                break
        return " ".join(ordered) if ordered else goal[:80]

    def _extract_trial_query(self, goal: str, drugs: list[str]) -> str:
        lowered = goal.lower()
        conditions = [
            "type 2 diabetes",
            "diabetes",
            "hypertension",
            "heart failure",
            "chronic kidney disease",
            "obesity",
            "asthma",
            "arthritis",
            "depression",
            "alzheimer",
        ]
        for cond in conditions:
            if cond in lowered:
                return f"{cond} {drugs[0]}" if drugs else cond
        return drugs[0] if drugs else self._extract_pubmed_query(goal, drugs)
