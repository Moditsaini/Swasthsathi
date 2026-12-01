"""HTTP resilience tests for PubMed, OpenFDA, and ClinicalTrials.gov tools using respx."""

from __future__ import annotations

import httpx
import pytest
import respx

from swasthsathi.config import Settings
from swasthsathi.tools.clinical_trials import CLINICAL_TRIALS_URL, ClinicalTrialsTool
from swasthsathi.tools.openfda import OPENFDA_EVENT_URL, OPENFDA_LABEL_URL, OpenFDADrugTool
from swasthsathi.tools.pubmed import ESEARCH_URL, ESUMMARY_URL, PubMedSearchTool


@pytest.mark.asyncio
@respx.mock
async def test_pubmed_search_success() -> None:
    respx.get(ESEARCH_URL).mock(
        return_value=httpx.Response(200, json={"esearchresult": {"idlist": ["123456"]}})
    )
    respx.get(ESUMMARY_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "result": {
                    "123456": {
                        "title": "Metformin and Vitamin B12 levels.",
                        "fulljournalname": "Diabetes Care",
                        "pubdate": "2024 Jan",
                        "authors": [{"name": "Doe J"}],
                    }
                }
            },
        )
    )
    tool = PubMedSearchTool(Settings())
    res = await tool.execute(query="metformin vitamin b12", max_results=3)
    assert res.success is True
    assert res.data["count"] == 1
    assert res.data["articles"][0]["pmid"] == "123456"


@pytest.mark.asyncio
@respx.mock
async def test_openfda_404_returns_not_found() -> None:
    respx.get(OPENFDA_LABEL_URL).mock(return_value=httpx.Response(404, json={"error": "Not Found"}))
    tool = OpenFDADrugTool(Settings())
    res = await tool.execute(drug_name="nonexistentdrugxyz")
    assert res.success is False
    assert res.error_type == "NotFoundError"


@pytest.mark.asyncio
@respx.mock
async def test_openfda_success_with_adverse_events() -> None:
    respx.get(OPENFDA_LABEL_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "set_id": "abc-123",
                        "openfda": {"generic_name": ["METFORMIN"], "brand_name": ["GLUCOPHAGE"]},
                        "boxed_warning": ["Lactic acidosis warning."],
                    }
                ]
            },
        )
    )
    respx.get(OPENFDA_EVENT_URL).mock(
        return_value=httpx.Response(
            200,
            json={"results": [{"term": "NAUSEA", "count": 500}]},
        )
    )
    tool = OpenFDADrugTool(Settings())
    res = await tool.execute(drug_name="metformin")
    assert res.success is True
    assert res.data["generic_names"] == ["METFORMIN"]
    assert res.data["top_reported_adverse_events"][0]["reaction"] == "NAUSEA"


@pytest.mark.asyncio
@respx.mock
async def test_clinical_trials_timeout_handled_gracefully() -> None:
    respx.get(CLINICAL_TRIALS_URL).mock(side_effect=httpx.ReadTimeout("timed out"))
    tool = ClinicalTrialsTool(Settings())
    res = await tool.execute(condition_or_query="diabetes")
    assert res.success is False
    assert res.error_type == "TimeoutError"
