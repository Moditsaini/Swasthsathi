"""Tests for synthetic evaluation trace generation and monitoring precision/recall metrics."""

from __future__ import annotations

from pathlib import Path

import pytest

from swasthsathi.config import Settings
from swasthsathi.evals.evaluate import run_evaluation_suite


@pytest.mark.asyncio
async def test_synthetic_eval_suite_achieves_high_precision_and_recall(tmp_path: Path) -> None:
    labeled, mon_report, paths = await run_evaluation_suite(
        out_dir=tmp_path,
        settings=Settings(llm_provider="rule_based"),
        live=False,
    )
    assert len(labeled) == 12
    assert mon_report.precision >= 0.90
    assert mon_report.recall >= 0.90
    assert mon_report.f1_score >= 0.90
    assert paths["labeled_traces"].exists()
    assert paths["monitoring_html"].exists()
    assert paths["monitoring_md"].exists()
    html_text = paths["monitoring_html"].read_text(encoding="utf-8")
    assert "Confusion Matrix" in html_text
    assert "Precision" in html_text
