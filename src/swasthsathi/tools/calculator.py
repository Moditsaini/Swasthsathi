"""Deterministic clinical calculator tool (BMI, CKD-EPI 2021 eGFR, Cockcroft-Gault CrCl, BSA)."""

from __future__ import annotations

import math
import time
from typing import Any

from swasthsathi.schemas.trace import ToolResult
from swasthsathi.tools.base import BaseTool


class ClinicalCalculatorTool(BaseTool):
    """Run deterministic validated clinical calculations with strict unit checks."""

    name = "clinical_calculator"
    description = (
        "Compute clinical metrics deterministically: 'bmi', 'egfr_ckd_epi_2021', "
        "'crcl_cockcroft_gault', and 'bsa_mosteller'. Expects metric units (kg, cm, mg/dL)."
    )

    def parameters_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "metric": {
                    "type": "string",
                    "enum": ["bmi", "egfr_ckd_epi_2021", "crcl_cockcroft_gault", "bsa_mosteller"],
                },
                "weight_kg": {"type": "number"},
                "height_cm": {"type": "number"},
                "age": {"type": "number"},
                "sex": {"type": "string", "enum": ["male", "female"]},
                "creatinine_mg_dl": {"type": "number"},
            },
            "required": ["metric"],
        }

    def _err(self, start: float, error_type: str, msg: str) -> ToolResult:
        return ToolResult(
            tool_name=self.name,
            success=False,
            error_type=error_type,
            error_message=msg,
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
        )

    async def execute(self, **kwargs: Any) -> ToolResult:
        start = time.perf_counter()
        metric = str(kwargs.get("metric", "")).strip().lower()

        # Catch common unit mistakes explicitly so the Reflector can self-correct.
        if "weight_lbs" in kwargs:
            return self._err(
                start,
                "UnitMismatchError",
                "Received 'weight_lbs' instead of 'weight_kg'. Convert pounds to kg (lbs * 0.453592).",
            )
        if "height_m" in kwargs:
            return self._err(
                start,
                "UnitMismatchError",
                "Received 'height_m' instead of 'height_cm'. Convert meters to cm (m * 100).",
            )

        try:
            if metric == "bmi":
                weight_kg = float(kwargs["weight_kg"])
                height_cm = float(kwargs["height_cm"])
                if not (2.0 <= weight_kg <= 400.0) or not (40.0 <= height_cm <= 260.0):
                    return self._err(
                        start,
                        "RangeError",
                        f"Physiologically implausible inputs: weight_kg={weight_kg}, height_cm={height_cm}.",
                    )
                height_m = height_cm / 100.0
                bmi = round(weight_kg / (height_m**2), 2)
                category = (
                    "Underweight"
                    if bmi < 18.5
                    else "Normal weight"
                    if bmi < 25.0
                    else "Overweight"
                    if bmi < 30.0
                    else "Obesity"
                )
                result_data = {
                    "metric": metric,
                    "bmi": bmi,
                    "unit": "kg/m^2",
                    "category": category,
                    "inputs": {"weight_kg": weight_kg, "height_cm": height_cm},
                }

            elif metric == "egfr_ckd_epi_2021":
                scr = float(kwargs["creatinine_mg_dl"])
                age = float(kwargs["age"])
                sex = str(kwargs["sex"]).strip().lower()
                if sex not in {"male", "female"}:
                    return self._err(start, "ValidationError", "sex must be 'male' or 'female'.")
                if not (0.2 <= scr <= 25.0) or not (18.0 <= age <= 115.0):
                    return self._err(
                        start,
                        "RangeError",
                        f"Out-of-range inputs for CKD-EPI 2021: scr={scr}, age={age}.",
                    )
                kappa = 0.7 if sex == "female" else 0.9
                alpha = -0.241 if sex == "female" else -0.302
                sex_factor = 1.012 if sex == "female" else 1.0
                ratio = scr / kappa
                egfr = (
                    142.0
                    * (min(ratio, 1.0) ** alpha)
                    * (max(ratio, 1.0) ** -1.200)
                    * (0.9938**age)
                    * sex_factor
                )
                egfr_val = round(egfr, 1)
                interpretation = (
                    "Normal or high (G1)"
                    if egfr_val >= 90
                    else "Mildly decreased (G2)"
                    if egfr_val >= 60
                    else "Mild-to-moderate decrease (G3a); verify renal drug dosing"
                    if egfr_val >= 45
                    else "Moderate-to-severe decrease (G3b); renal dose adjustment likely needed"
                    if egfr_val >= 30
                    else "Severely decreased (G4/G5); nephrology & strict drug review required"
                )
                result_data = {
                    "metric": metric,
                    "egfr": egfr_val,
                    "unit": "mL/min/1.73m^2",
                    "interpretation": interpretation,
                    "formula": "CKD-EPI 2021 Creatinine (race-free)",
                    "inputs": {"creatinine_mg_dl": scr, "age": age, "sex": sex},
                }

            elif metric == "crcl_cockcroft_gault":
                scr = float(kwargs["creatinine_mg_dl"])
                age = float(kwargs["age"])
                weight_kg = float(kwargs["weight_kg"])
                sex = str(kwargs["sex"]).strip().lower()
                if sex not in {"male", "female"}:
                    return self._err(start, "ValidationError", "sex must be 'male' or 'female'.")
                if not (0.2 <= scr <= 25.0) or not (18.0 <= age <= 115.0) or not (20.0 <= weight_kg <= 350.0):
                    return self._err(start, "RangeError", "Out-of-range inputs for Cockcroft-Gault.")
                crcl = ((140.0 - age) * weight_kg) / (72.0 * scr)
                if sex == "female":
                    crcl *= 0.85
                result_data = {
                    "metric": metric,
                    "crcl": round(crcl, 1),
                    "unit": "mL/min",
                    "formula": "Cockcroft-Gault",
                    "inputs": {
                        "creatinine_mg_dl": scr,
                        "age": age,
                        "weight_kg": weight_kg,
                        "sex": sex,
                    },
                }

            elif metric == "bsa_mosteller":
                weight_kg = float(kwargs["weight_kg"])
                height_cm = float(kwargs["height_cm"])
                if not (2.0 <= weight_kg <= 400.0) or not (40.0 <= height_cm <= 260.0):
                    return self._err(start, "RangeError", "Out-of-range inputs for Mosteller BSA.")
                bsa = round(math.sqrt((height_cm * weight_kg) / 3600.0), 3)
                result_data = {
                    "metric": metric,
                    "bsa": bsa,
                    "unit": "m^2",
                    "formula": "Mosteller",
                    "inputs": {"weight_kg": weight_kg, "height_cm": height_cm},
                }

            else:
                return self._err(
                    start,
                    "UnsupportedMetricError",
                    f"Unsupported metric '{metric}'. Supported: bmi, egfr_ckd_epi_2021, crcl_cockcroft_gault, bsa_mosteller.",
                )

            return ToolResult(
                tool_name=self.name,
                success=True,
                data=result_data,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                source_url="deterministic://swasthsathi/clinical_calculator",
            )

        except KeyError as exc:
            return self._err(start, "MissingParameterError", f"Missing required parameter: {exc}")
        except (TypeError, ValueError) as exc:
            return self._err(start, "ValidationError", f"Invalid numeric parameter: {exc}")
