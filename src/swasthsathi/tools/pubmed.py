"""Live NCBI PubMed E-utilities biomedical literature search tool."""

from __future__ import annotations

import time
from typing import Any

import httpx

from swasthsathi.config import Settings
from swasthsathi.schemas.trace import ToolResult
from swasthsathi.tools.base import BaseTool

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"


class PubMedSearchTool(BaseTool):
    """Search peer-reviewed biomedical literature live via NCBI PubMed E-utilities."""

    name = "pubmed_search"
    description = (
        "Search PubMed for peer-reviewed clinical studies, reviews, and safety evidence. "
        "Returns article titles, PMIDs, journals, publication dates, and PubMed URLs."
    )

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()

    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "PubMed search query string"},
                "max_results": {
                    "type": "integer",
                    "default": 5,
                    "description": "Maximum number of articles to return (1-10)",
                },
            },
            "required": ["query"],
        }

    async def execute(self, **kwargs: Any) -> ToolResult:
        start = time.perf_counter()
        query = str(kwargs.get("query", "")).strip()
        max_results = max(1, min(int(kwargs.get("max_results", 5)), 10))

        if not query:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type="ValidationError",
                error_message="PubMed query string cannot be empty.",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
            )

        common_params: dict[str, str] = {
            "db": "pubmed",
            "retmode": "json",
            "email": self.settings.ncbi_email,
        }
        if self.settings.ncbi_api_key:
            common_params["api_key"] = self.settings.ncbi_api_key

        try:
            async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
                search_resp = await client.get(
                    ESEARCH_URL,
                    params={
                        **common_params,
                        "term": query,
                        "retmax": str(max_results),
                        "sort": "relevance",
                    },
                )
                search_resp.raise_for_status()
                search_json = search_resp.json()

                id_list: list[str] = search_json.get("esearchresult", {}).get("idlist", [])
                if not id_list:
                    return ToolResult(
                        tool_name=self.name,
                        success=False,
                        error_type="EmptyResult",
                        error_message=f"No PubMed articles found for query: '{query}'.",
                        latency_ms=round((time.perf_counter() - start) * 1000, 2),
                        source_url=str(search_resp.url),
                    )

                summary_resp = await client.get(
                    ESUMMARY_URL,
                    params={**common_params, "id": ",".join(id_list)},
                )
                summary_resp.raise_for_status()
                summary_json = summary_resp.json().get("result", {})

            articles: list[dict[str, Any]] = []
            for pmid in id_list:
                item = summary_json.get(pmid)
                if not isinstance(item, dict):
                    continue
                authors = [a.get("name", "") for a in item.get("authors", [])[:3] if a.get("name")]
                articles.append(
                    {
                        "pmid": pmid,
                        "title": item.get("title", "Untitled").rstrip("."),
                        "journal": item.get("fulljournalname") or item.get("source", "Unknown"),
                        "pubdate": item.get("pubdate", "Unknown"),
                        "authors": authors,
                        "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                    }
                )

            return ToolResult(
                tool_name=self.name,
                success=True,
                data={"query": query, "count": len(articles), "articles": articles},
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                source_url=f"https://pubmed.ncbi.nlm.nih.gov/?term={query.replace(' ', '+')}",
            )

        except httpx.TimeoutException as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type="TimeoutError",
                error_message=f"PubMed API request timed out: {exc}",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
            )
        except httpx.HTTPStatusError as exc:
            return ToolResult(
                tool_name=self.name,
                success=False,
                error_type="HTTPStatusError",
                error_message=f"PubMed returned HTTP {exc.response.status_code}",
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
