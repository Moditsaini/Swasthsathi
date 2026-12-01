"""API integration tests for the FastAPI backend."""

from __future__ import annotations

from fastapi.testclient import TestClient

from swasthsathi.api.server import create_app
from swasthsathi.config import Settings


def test_fastapi_health_and_tools() -> None:
    app = create_app(Settings(llm_provider="rule_based"))
    client = TestClient(app)

    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert (
        "text/html" in root_resp.headers.get("content-type", "")
        or root_resp.json()["status"] == "ok"
    )

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    body = health_resp.json()
    assert body["status"] == "ok"
    assert body["tools_count"] == 4

    api_health_resp = client.get("/api/health")
    assert api_health_resp.status_code == 200
    assert api_health_resp.json()["fastapi"]["status"] == "ok"

    history_resp = client.get("/api/history")
    assert history_resp.status_code == 200
    assert "records" in history_resp.json()

    tools_resp = client.get("/api/tools")
    assert tools_resp.status_code == 200
    tool_names = {t["name"] for t in tools_resp.json()["tools"]}
    assert {
        "openfda_drug_lookup",
        "pubmed_search",
        "clinical_trials_search",
        "clinical_calculator",
    }.issubset(tool_names)


def test_fastapi_monitoring_endpoint() -> None:
    app = create_app(Settings(llm_provider="rule_based"))
    client = TestClient(app)
    resp = client.get("/api/monitoring")
    assert resp.status_code == 200
    data = resp.json()
    assert "monitoring_report" in data
    assert "recent_errors" in data

    err_resp = client.get("/api/monitoring/errors")
    assert err_resp.status_code == 200
    assert "events" in err_resp.json()
