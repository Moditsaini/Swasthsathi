"""Schemas for structured final output reports and citations."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from swasthsathi.schemas.trace import ReflectionEvent


class Citation(BaseModel):
    """Verifiable source citation linked to a live API or deterministic tool."""

    source: str
    reference_id: str
    title_or_summary: str
    url: str | None = None


class ReportSection(BaseModel):
    """Structured finding block inside the final report."""

    heading: str
    summary: str
    key_points: list[str] = Field(default_factory=list)
    supporting_tool: str
    status: str = "verified"


class FinalHealthReport(BaseModel):
    """Final structured Markdown/JSON deliverable summarizing what the agent did and why."""

    report_id: str
    goal: str
    executive_summary: str
    findings: list[ReportSection] = Field(default_factory=list)
    execution_narrative: str
    self_corrections_made: list[ReflectionEvent] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    limitations_and_assumptions: list[str] = Field(default_factory=list)
    medical_disclaimer: str = (
        "MEDICAL DISCLAIMER: SwasthSathi provides evidence synthesis from public biomedical "
        "databases (PubMed, OpenFDA, ClinicalTrials.gov) and standard clinical equations for "
        "educational and clinician-preparation purposes only. It is NOT medical advice, diagnosis, "
        "or a prescription. Always consult a qualified healthcare professional before making "
        "clinical or medication decisions."
    )
    metadata: dict[str, Any] = Field(default_factory=dict)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
