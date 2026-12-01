"""Live ClinicalTrials.gov v2 API search tool."""

from __future__ import annotations

import time
from typing import Any

import httpx

from swasthsathi.config import Settings
from swasthsathi.schemas.trace import ToolResult
from swasthsathi.tools.base import BaseTool

CLINICAL_TRIALS_URL = "https://clinicaltrials.gov/api/v2/studies"


class ClinicalTrialsTool(BaseTool):
    """Search ClinicalTrials.gov v2 API for active or completed clinical trials."""

    name = "clinical_trials_search"
    description = (
        "Search ClinicalTrials.gov for clinical trials by condition or intervention. "
        "Returns NCT IDs, titles, recruitment status, phases, and conditions."
    )

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()

    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "condition_or_query": {
                    "type": "string",
                    "description": "Disease, condition, or intervention query",
                },
                "status": {
                    "type": "string",
                    "default": "RECRUITING",
                    "description": "Optional trial status filter (e.g., RECRUITING, COMPLETED, ALL)",
                },
                "max_results": {"type": "integer", "default": 4},
            },
            "required": ["condition_or_query"],
        }

    async def execute(self, **kwargs: Any) -> ToolResult:
        start = time.perf_counter()
        query = str(kwargs.get("condition_or_query", "")).strip()
        status_filter = str(kwargs.get("status", "RECRUITING")).strip().upper()
        max_results = max(1, min(int(kwargs.get("max_results", 4)), 10))

        if not query:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type="ValidationError",
                error_message="condition_or_query cannot be empty.",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
            )

        params: dict[str, Any] = {
            "query.term": query,
            "pageSize": max_results,
            "format": "json",
        }
        if status_filter and status_filter != "ALL":
            params["filter.overallStatus"] = status_filter

        try:
            async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
                resp = await client.get(CLINICAL_TRIALS_URL, params=params)
                resp.raise_for_status()
                payload = resp.json()

            studies = payload.get("studies", [])
            if not studies:
                return ToolResult(
                    tool_name=self.name,
                    success=False,
                    error_type="EmptyResult",
                    error_message=(
                        f"No clinical trials found for '{query}' with status '{status_filter}'."
                    ),
                    latency_ms=round((time.perf_counter() - start) * 1000, 2),
                    source_url=str(resp.url),
                )

            parsed: list[dict[str, Any]] = []
            for study in studies:
                proto = study.get("protocolSection", {})
                ident = proto.get("identificationModule", {})
                status_mod = proto.get("statusModule", {})
                design_mod = proto.get("designModule", {})
                cond_mod = proto.get("conditionsModule", {})
                nct_id = ident.get("nctId", "UNKNOWN")
                parsed.append(
                    {
                        "nct_id": nct_id,
                        "title": ident.get("briefTitle", "Untitled trial"),
                        "overall_status": status_mod.get("overallStatus", "UNKNOWN"),
                        "phases": design_mod.get("phases", []),
                        "conditions": cond_mod.get("conditions", [])[:4],
                        "url": f"https://clinicaltrials.gov/study/{nct_id}",
                    }
                )

            return ToolResult(
                tool_name=self.name,
                success=True,
                data={"query": query, "status_filter": status_filter, "studies": parsed},
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                source_url=str(resp.url),
            )

        except httpx.TimeoutException as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type="TimeoutError",
                error_message=f"ClinicalTrials.gov API timed out: {exc}",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
            )
        except httpx.HTTPStatusError as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type="HTTPStatusError",
                error_message=f"ClinicalTrials.gov returned HTTP {exc.response.status_code}",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
            )
        except Exception as exc:  # noqa: BLE001
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type=type(exc).__name__,
                error_message=str(exc),
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
            )
