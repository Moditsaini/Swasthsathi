"""Synthetic trace generation and precision/recall evaluation."""

from swasthsathi.evals.evaluate import run_evaluation_suite
from swasthsathi.evals.synthetic_generator import SYNTHETIC_SCENARIOS, generate_labeled_traces

__all__ = [
    "SYNTHETIC_SCENARIOS",
    "generate_labeled_traces",
    "run_evaluation_suite",
]
