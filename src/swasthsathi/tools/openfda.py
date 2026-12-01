"""Live OpenFDA drug labeling and adverse-event lookup tool."""

from __future__ import annotations

import time
from typing import Any

import httpx

from swasthsathi.config import Settings
from swasthsathi.schemas.trace import ToolResult
from swasthsathi.tools.base import BaseTool

OPENFDA_LABEL_URL = "https://api.fda.gov/drug/label.json"
OPENFDA_EVENT_URL = "https://api.fda.gov/drug/event.json"


def _clip(items: list[str] | None, limit: int = 450) -> str | None:
    if not items:
        return None
    text = " ".join(str(x).strip() for x in items if x).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


class OpenFDADrugTool(BaseTool):
    """Fetch official FDA drug label warnings, interactions, and adverse events."""

    name = "openfda_drug_lookup"
    description = (
        "Query OpenFDA drug labeling and FAERS adverse event endpoints for a medication's "
        "warnings, contraindications, drug interactions, and top reported reactions."
    )

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()

    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "drug_name": {
                    "type": "string",
                    "description": "Generic or brand medication name (e.g., 'metformin')",
                },
                "include_adverse_events": {
                    "type": "boolean",
                    "default": True,
                    "description": "Also fetch top reported FAERS adverse reactions",
                },
            },
            "required": ["drug_name"],
        }

    async def execute(self, **kwargs: Any) -> ToolResult:
        start = time.perf_counter()
        drug_name = str(kwargs.get("drug_name", "")).strip()
        include_events = bool(kwargs.get("include_adverse_events", True))

        if not drug_name:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type="ValidationError",
                error_message="drug_name cannot be empty.",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
            )

        clean_name = drug_name.replace('"', "").strip()
        search_expr = (
            f'openfda.generic_name:"{clean_name}" OR openfda.brand_name:"{clean_name}"'
        )

        try:
            async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
                label_resp = await client.get(
                    OPENFDA_LABEL_URL,
                    params={"search": search_expr, "limit": 1},
                )
                if label_resp.status_code == 404:
                    return ToolResult(
                        tool_name=self.name,
                        success=False,
                        error_type="NotFoundError",
                        error_message=f"No OpenFDA drug label found for '{drug_name}'.",
                        latency_ms=round((time.perf_counter() - start) * 1000, 2),
                        source_url=str(label_resp.url),
                    )
                label_resp.raise_for_status()
                label_payload = label_resp.json()
                results = label_payload.get("results", [])
                if not results:
                    return ToolResult(
                        tool_name=self.name,
                        success=False,
                        error_type="EmptyResult",
                        error_message=f"OpenFDA returned no label entries for '{drug_name}'.",
                        latency_ms=round((time.perf_counter() - start) * 1000, 2),
                    )

                label = results[0]
                openfda_meta = label.get("openfda", {})

                top_reactions: list[dict[str, Any]] = []
                if include_events:
                    event_resp = await client.get(
                        OPENFDA_EVENT_URL,
                        params={
                            "search": f'patient.drug.medicinalproduct:"{clean_name}"',
                            "count": "patient.reaction.reactionmeddrapt.exact",
                            "limit": 5,
                        },
                    )
                    if event_resp.status_code == 200:
                        top_reactions = [
                            {"reaction": r.get("term"), "report_count": r.get("count")}
                            for r in event_resp.json().get("results", [])[:5]
                        ]

            data = {
                "queried_drug": drug_name,
                "generic_names": openfda_meta.get("generic_name", [])[:3],
                "brand_names": openfda_meta.get("brand_name", [])[:3],
                "set_id": label.get("set_id") or label.get("id", "openfda-label"),
                "indications_and_usage": _clip(label.get("indications_and_usage")),
                "boxed_warning": _clip(label.get("boxed_warning")),
                "warnings_and_cautions": _clip(
                    label.get("warnings_and_cautions") or label.get("warnings")
                ),
                "contraindications": _clip(label.get("contraindications")),
                "drug_interactions": _clip(label.get("drug_interactions")),
                "top_reported_adverse_events": top_reactions,
            }

            return ToolResult(
                tool_name=self.name,
                success=True,
                data=data,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                source_url=str(label_resp.url),
            )

        except httpx.TimeoutException as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type="TimeoutError",
                error_message=f"OpenFDA API request timed out: {exc}",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
            )
        except httpx.HTTPStatusError as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type="HTTPStatusError",
                error_message=f"OpenFDA returned HTTP {exc.response.status_code}",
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
