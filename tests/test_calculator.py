"""Unit tests for deterministic clinical calculators and unit-mismatch checks."""

from __future__ import annotations

import pytest

from swasthsathi.tools.calculator import ClinicalCalculatorTool


@pytest.mark.asyncio
async def test_bmi_metric_success() -> None:
    tool = ClinicalCalculatorTool()
    res = await tool.execute(metric="bmi", weight_kg=75, height_cm=175)
    assert res.success is True
    assert res.data["bmi"] == 24.49
    assert res.data["category"] == "Normal weight"


@pytest.mark.asyncio
async def test_egfr_ckd_epi_2021_success() -> None:
    tool = ClinicalCalculatorTool()
    res = await tool.execute(
        metric="egfr_ckd_epi_2021",
        creatinine_mg_dl=1.4,
        age=64,
        sex="male",
    )
    assert res.success is True
    assert 50.0 < res.data["egfr"] < 65.0
    assert "G3a" in res.data["interpretation"]


@pytest.mark.asyncio
async def test_unit_mismatch_lbs_detected() -> None:
    tool = ClinicalCalculatorTool()
    res = await tool.execute(metric="bmi", weight_lbs=180, height_cm=175)
    assert res.success is False
    assert res.error_type == "UnitMismatchError"
    assert "weight_kg" in (res.error_message or "")


@pytest.mark.asyncio
async def test_out_of_range_creatinine_rejected() -> None:
    tool = ClinicalCalculatorTool()
    res = await tool.execute(
        metric="egfr_ckd_epi_2021",
        creatinine_mg_dl=40.0,
        age=50,
        sex="female",
    )
    assert res.success is False
    assert res.error_type == "RangeError"
