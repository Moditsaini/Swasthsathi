"""Self-correction and failure-diagnosis reflector module."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from swasthsathi.agent.planner import BRAND_TO_GENERIC
from swasthsathi.schemas.plan import PlanStep
from swasthsathi.schemas.trace import ReflectionEvent, ToolResult


class Reflector:
    """Diagnoses tool failures or anomalies and selects a concrete recovery action."""

    def reflect(
        self,
        step: PlanStep,
        args_used: dict[str, Any],
        result: ToolResult,
        attempt: int,
    ) -> ReflectionEvent:
        err_type = result.error_type or "UnknownError"
        err_msg = result.error_message or "Tool execution failed."

        # 1. Unit mismatch on deterministic clinical calculator -> convert & rephrase args
        if err_type == "UnitMismatchError" and step.tool_name == "clinical_calculator":
            revised = deepcopy(args_used)
            changes: list[str] = []
            if "weight_lbs" in revised:
                lbs = float(revised.pop("weight_lbs"))
                revised["weight_kg"] = round(lbs * 0.45359237, 2)
                changes.append(f"converted weight_lbs={lbs} to weight_kg={revised['weight_kg']}")
            if "height_m" in revised:
                hm = float(revised.pop("height_m"))
                revised["height_cm"] = round(hm * 100.0, 2)
                changes.append(f"converted height_m={hm} to height_cm={revised['height_cm']}")
            return ReflectionEvent(
                step_id=step.step_id,
                attempt=attempt,
                failure_reason=f"{err_type}: {err_msg}",
                diagnosis="Clinical calculator requires metric units; detected non-metric parameter.",
                recovery_action="rephrase_args",
                revised_tool_name=step.tool_name,
                revised_tool_args=revised,
                resolved=bool(changes),
            )

        # 2. Transient network timeout / 5xx / malformed JSON -> retry first, then fallback
        if err_type in {"TimeoutError", "HTTPStatusError", "SchemaError"}:
            if attempt == 1:
                return ReflectionEvent(
                    step_id=step.step_id,
                    attempt=attempt,
                    failure_reason=f"{err_type}: {err_msg}",
                    diagnosis="Transient upstream failure or payload corruption; retrying same tool once.",
                    recovery_action="retry",
                    revised_tool_name=step.tool_name,
                    revised_tool_args=deepcopy(args_used),
                )
            if step.fallback_tool:
                fb_args = self._build_fallback_args(step, args_used)
                return ReflectionEvent(
                    step_id=step.step_id,
                    attempt=attempt,
                    failure_reason=f"{err_type}: {err_msg}",
                    diagnosis=(
                        f"Repeated failure on '{step.tool_name}'; switching to fallback tool "
                        f"'{step.fallback_tool}'."
                    ),
                    recovery_action="fallback_tool",
                    revised_tool_name=step.fallback_tool,
                    revised_tool_args=fb_args,
                )

        # 3. NotFoundError or EmptyResult -> relax/normalize query or switch to fallback tool
        if err_type in {"NotFoundError", "EmptyResult"}:
            if attempt == 1:
                revised = self._relax_query_args(step.tool_name, args_used)
                if revised != args_used:
                    return ReflectionEvent(
                        step_id=step.step_id,
                        attempt=attempt,
                        failure_reason=f"{err_type}: {err_msg}",
                        diagnosis="Query returned no records; normalizing/broadening query parameters.",
                        recovery_action="rephrase_args",
                        revised_tool_name=step.tool_name,
                        revised_tool_args=revised,
                    )
            if step.fallback_tool:
                return ReflectionEvent(
                    step_id=step.step_id,
                    attempt=attempt,
                    failure_reason=f"{err_type}: {err_msg}",
                    diagnosis=(
                        f"'{step.tool_name}' yielded no matching records; falling back to "
                        f"'{step.fallback_tool}'."
                    ),
                    recovery_action="fallback_tool",
                    revised_tool_name=step.fallback_tool,
                    revised_tool_args=self._build_fallback_args(step, args_used),
                )

        # 4. Unrecoverable -> abort step gracefully and document limitation
        return ReflectionEvent(
            step_id=step.step_id,
            attempt=attempt,
            failure_reason=f"{err_type}: {err_msg}",
            diagnosis="No viable retry or fallback left; marking step failed for transparent reporting.",
            recovery_action="abort_step",
            resolved=False,
        )

    def _relax_query_args(self, tool_name: str, args_used: dict[str, Any]) -> dict[str, Any]:
        revised = deepcopy(args_used)
        if tool_name == "openfda_drug_lookup":
            raw = str(revised.get("drug_name", "")).lower().strip()
            if raw in BRAND_TO_GENERIC:
                revised["drug_name"] = BRAND_TO_GENERIC[raw]
            elif " " in raw:
                revised["drug_name"] = raw.split()[0]
        elif tool_name == "clinical_trials_search":
            if revised.get("status", "RECRUITING") != "ALL":
                revised["status"] = "ALL"
            else:
                q = str(revised.get("condition_or_query", "")).split()
                if len(q) > 2:
                    revised["condition_or_query"] = " ".join(q[:2])
        elif tool_name == "pubmed_search":
            q = str(revised.get("query", "")).split()
            if len(q) > 2:
                revised["query"] = " ".join(q[:2])
        return revised

    def _build_fallback_args(self, step: PlanStep, args_used: dict[str, Any]) -> dict[str, Any]:
        if step.fallback_args:
            return deepcopy(step.fallback_args)
        fb = step.fallback_tool
        if fb == "pubmed_search":
            term = (
                args_used.get("drug_name")
                or args_used.get("condition_or_query")
                or args_used.get("query")
                or step.description
            )
            return {"query": f"{term} safety clinical evidence", "max_results": 4}
        if fb == "clinical_trials_search":
            term = args_used.get("query") or args_used.get("drug_name") or step.description
            return {"condition_or_query": str(term), "status": "ALL", "max_results": 3}
        return deepcopy(args_used)
