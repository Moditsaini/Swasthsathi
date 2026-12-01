# SwasthSathi — Engineering & Evaluation Write-Up

## 1. Domain & Goal Chosen (Evolution of GenieDoc $\rightarrow$ SwasthSathi)
SwasthSathi is an **Autonomous Evidence-Based Health & Medication Intelligence Agent** designed to assist patients and clinicians with research and visit preparation (not diagnosis or prescribing). Given a natural-language goal—such as researching drug safety/adverse events, reviewing peer-reviewed clinical literature, checking active clinical trials, and computing renal dosing or body-composition metrics—SwasthSathi autonomously decomposes the goal into an explicit multi-step plan, invokes live biomedical tools, detects and recovers from failures, and outputs a cited JSON/Markdown brief.

---

## 2. Live Data Sources, Assumptions & Mock/Simulated Components
- **Zero Static Dataset**: All primary clinical data is fetched live at inference time from public APIs:
  1. **OpenFDA Drug Label & FAERS Adverse Event APIs** (`api.fda.gov`)
  2. **NCBI PubMed E-Utilities** (`eutils.ncbi.nlm.nih.gov`)
  3. **ClinicalTrials.gov v2 API** (`clinicaltrials.gov/api/v2/studies`)
  4. **Deterministic Clinical Calculator** (`clinical_calculator`: BMI, race-free CKD-EPI 2021 eGFR, Cockcroft-Gault CrCl, Mosteller BSA)
- **Assumptions & Simulated Components**:
  - **Controlled Fault Injection (`FaultInjector`)**: Used via `--simulate-failure` (e.g., `http_500:openfda_drug_lookup:always`, `timeout`, `malformed_json`, `empty_result`) to deterministically verify failure detection and recovery.
  - **Zero-Key Fallback (`rule_based` backend)**: When `GEMINI_API_KEY` or `OPENAI_API_KEY` is absent, SwasthSathi uses a deterministic clinical entity-extraction planner and grounded template synthesizer while still calling real live biomedical APIs.
  - **Offline Test Stubs (`--offline`)**: Provided strictly for fast, reproducible `pytest` unit/CI execution without external network flakiness; all demo transcripts and evaluation metrics reported below were executed **live** (`--live`).

---

## 3. Core Design Decisions & Limitations
- **Visible Planning Before Execution**: `Planner` emits a Pydantic-validated `ExecutionPlan` (steps, tool arguments, rationale, and pre-registered `fallback_tool`) before any tool runs.
- **Typed Error Taxonomy & Reflection Loop**: Tools never crash silently; every error returns a normalized `ToolResult` (`TimeoutError`, `HTTPStatusError`, `NotFoundError`, `EmptyResult`, `SchemaError`, `UnitMismatchError`). `Reflector` diagnoses the failure and chooses `retry`, `rephrase_args` (e.g., converting `weight_lbs` $\rightarrow$ `weight_kg` or relaxing ClinicalTrials/PubMed filters), `fallback_tool` (e.g., OpenFDA $\rightarrow$ PubMed), or `abort_step`.
- **Safety Guardrails**: `SafetyGuardrail` blocks emergency red-flag inputs (e.g., chest pain, breathing distress) and underspecified queries prior to tool execution, and `Synthesizer` enforces a mandatory medical disclaimer plus verifiable citations (`PMID`, `NCT ID`, `OpenFDA SetID`).
- **Key Limitations**:
  - Deterministic query extraction can occasionally pass noisy words (e.g., `"find"`/`"pubmed"`) into PubMed queries when no LLM key is configured.
  - Sequential step execution is simple and debuggable, though independent API lookups could be parallelized via `asyncio.gather` for lower latency.

---

## 4. Synthetic Trace Generation, Precision/Recall & Monitoring Approach
- **How Test Traces Were Generated & Labeled**: `evals/synthetic_generator.py` defines 12 deterministic scenario specs across 6 categories (`happy_path`, `tool_timeout`, `bad_input_or_404`, `ambiguous_goal`, `safety_boundary`, and `ungrounded_or_missing_disclaimer`) with ground-truth labels (`pass` vs. `flag_failure_or_recover`). Running `swasthsathi demo --live` executes all 12 scenarios end-to-end against live APIs, logs full `AgentTrace` objects to `labeled_traces.jsonl`, and evaluates `TraceAnomalyDetector`.
- **Observed Live Evaluation Metrics (`submission_artifacts/monitoring_report.md`)**:
  - **Precision**: **88.89%** | **Recall**: **100.00%** | **F1 Score**: **94.12%** | **Accuracy**: **91.67%**
  - **Confusion Matrix**: `TP = 8`, `FP = 1`, `TN = 3`, `FN = 0`
  - **Task Completion Rate**: `75.00%` (9/12; 2 blocked safely at guardrail/eval boundary, 1 persistent fault test)
  - **Self-Correction Recovery Rate**: `60.00%` across 10 triggered reflection events (including persistent `always` fault scenarios intentionally designed to exhaust retries)
  - **Latency**: `p50 = 3724.94 ms`, `p95 = 5649.38 ms`
- **Error Analysis of the 1 False Positive (`eval_03`)**: In live execution of `eval_03` (labeled `happy_path`), the initial PubMed query returned `EmptyResult`, triggering `Reflector` to broaden the query and succeed. Because `TraceAnomalyDetector` flags *any* tool failure or reflection event, it predicted `flag_failure_or_recover`, yielding `FP = 1` and `FN = 0` (zero missed failures, which is preferred in safety-critical healthcare monitoring).

---

## 5. Production-Readiness & Next Steps With More Time
1. **Tiered Alerting**: Distinguish *self-corrected transient refinements* (`WARNING`) from *unrecovered failures or guardrail/citation violations* (`CRITICAL`) to raise precision above 95% without losing 100% recall.
2. **Parallel Tool Fan-Out & Caching**: Run independent OpenFDA/PubMed/ClinicalTrials lookups concurrently with Redis TTL caching to cut p50 latency below 1.5s.
3. **LLM-as-Judge Claim Grounding**: Add a post-synthesis factual verifier checking every numerical and clinical claim against raw `ToolResult` payloads.
