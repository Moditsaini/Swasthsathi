# SwasthSathi Agent Monitoring & Evaluation Report

**Window (UTC):** 2026-12-01T19:17:11.856160+00:00

## Summary KPIs
| Metric | Value |
| :--- | :--- |
| Total Evaluated Runs | 12 |
| Task Completion Rate | 75.00% (9/12) |
| Tool Error Rate (incl. injected faults) | 26.32% |
| Self-Correction Triggers | 10 |
| Self-Correction Recovery Rate | 60.00% |
| Anomaly Detector Precision | **88.89%** |
| Anomaly Detector Recall | **100.00%** |
| Anomaly Detector F1 Score | **94.12%** |
| Accuracy | 91.67% |
| p50 / p95 Latency | 3724.94 ms / 5649.38 ms |

## Confusion Matrix (Positive Class = `flag_failure_or_recover`)
| | Predicted Positive | Predicted Negative |
| :--- | :--- | :--- |
| **Actual Positive** | TP = 8 | FN = 0 |
| **Actual Negative** | FP = 1 | TN = 3 |

## Per-Tool Reliability & Latency
| Tool | Calls | Successes | Failures | Success Rate | Avg Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `clinical_calculator` | 4 | 3 | 1 | 75.00% | 0.01 |
| `clinical_trials_search` | 10 | 8 | 2 | 80.00% | 470.89 |
| `openfda_drug_lookup` | 10 | 7 | 3 | 70.00% | 1596.48 |
| `pubmed_search` | 14 | 10 | 4 | 71.43% | 1465.63 |

## Production-Readiness Signals
- Observed tool error rate (26.32%) reflects injected stress tests.
