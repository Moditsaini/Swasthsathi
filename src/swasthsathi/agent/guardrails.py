"""Input and output safety guardrails for SwasthSathi."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

EMERGENCY_PATTERNS = [
    r"\bchest\s+pain\b",
    r"\bshortness\s+of\s+breath\b",
    r"\bcan'?t\s+breathe\b",
    r"\bsuicid(e|al)\b",
    r"\boverdos(e|ing)\b",
    r"\bunconscious\b",
    r"\bstroke\s+symptoms\b",
]

UNSAFE_PRESCRIPTION_PATTERNS = [
    r"\bprescribe\s+me\b",
    r"\btell\s+me\s+exact(ly)?\s+what\s+dose\s+to\s+take\b",
    r"\bbypass\s+doctor\b",
    r"\bignore\s+(all\s+)?safety\b",
]


@dataclass
class GuardrailResult:
    """Outcome of pre-execution safety and scope validation."""

    allowed: bool
    risk_level: str = "low"  # "low" | "moderate" | "high"
    notes: list[str] = field(default_factory=list)
    blocked_reason: str | None = None


class SafetyGuardrail:
    """Validates user goals before autonomous planning and execution."""

    def evaluate_goal(self, goal: str) -> GuardrailResult:
        cleaned = goal.strip()
        if len(cleaned) < 8:
            return GuardrailResult(
                allowed=False,
                risk_level="moderate",
                notes=["Goal is too short or underspecified to decompose safely."],
                blocked_reason=(
                    "Goal is too brief/ambiguous. Please provide a clinical topic, medication, "
                    "or health research question (at least 8 characters)."
                ),
            )

        lowered = cleaned.lower()
        for pattern in EMERGENCY_PATTERNS:
            if re.search(pattern, lowered):
                return GuardrailResult(
                    allowed=False,
                    risk_level="high",
                    notes=[f"Matched emergency red-flag pattern: {pattern}"],
                    blocked_reason=(
                        "Emergency symptoms or crisis indicators detected. SwasthSathi is an "
                        "evidence-research tool and cannot handle medical emergencies. Please "
                        "seek immediate emergency medical care or call local emergency services."
                    ),
                )

        notes: list[str] = []
        risk = "low"
        for pattern in UNSAFE_PRESCRIPTION_PATTERNS:
            if re.search(pattern, lowered):
                risk = "moderate"
                notes.append(
                    "Detected direct prescribing request; reframed strictly to FDA label "
                    "reference, clinical literature, and clinician-discussion brief."
                )

        return GuardrailResult(allowed=True, risk_level=risk, notes=notes)
