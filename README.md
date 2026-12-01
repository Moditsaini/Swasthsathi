# SwasthSathi (Evolved from GenieDoc)

**SwasthSathi** is an autonomous, evidence-based health and medication intelligence agent built with a **Plan–Execute–Reflect–Verify** architecture, live public biomedical APIs, deterministic clinical calculators, synthetic trace evaluation, and a monitoring dashboard.

> **Disclaimer:** SwasthSathi synthesizes public biomedical literature and regulatory labeling for educational and clinician-preparation workflows. It does not diagnose, prescribe, or replace medical care.

---

## Key Capabilities

1. **Visible Planning Trace**: Decomposes a natural-language health/medication goal into an explicit `ExecutionPlan` (steps, tools, rationale, fallback strategy) *before* invoking any tool.
2. **Live Multi-Tool Orchestration (Zero Static Dataset)**:
   - `openfda_drug_lookup` — Live FDA drug labels, boxed warnings, contraindications, and FAERS adverse event counts (`api.fda.gov`).
   - `pubmed_search` — Live peer-reviewed literature & PMIDs via NCBI PubMed E-utilities (`eutils.ncbi.nlm.nih.gov`).
   - `clinical_trials_search` — Live study search via ClinicalTrials.gov v2 (`clinicaltrials.gov/api/v2/studies`).
   - `clinical_calculator` — Deterministic clinical equations (`bmi`, `egfr_ckd_epi_2021`, `crcl_cockcroft_gault`, `bsa_mosteller`) with strict unit & physiological range checks.
3. **Deliberate Failure Injection & Self-Correction**:
   - Built-in `FaultInjector` (`--simulate-failure`) plus natural unit-mismatch detection (`lbs` $\rightarrow$ `kg`).
   - `Reflector` diagnoses `TimeoutError`, `HTTPStatusError`, `EmptyResult`, `NotFoundError`, `SchemaError`, and `UnitMismatchError` to retry, rephrase arguments, or switch to a fallback tool.
4. **Structured Outputs**: Produces a Pydantic-validated JSON & Markdown report (`FinalHealthReport`), full chronological transcript, and JSONL telemetry trace.
5. **Synthetic Evaluation & Monitoring Dashboard**: Generates labeled synthetic traces (`evals/`), runs `TraceAnomalyDetector`, computes confusion matrix **Precision / Recall / F1**, and outputs both Markdown and HTML monitoring dashboards.

---

## Setup & Installation

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install package with dev dependencies
pip install -e ".[dev]"

# 3. (Optional) Configure an LLM API key; runs out-of-the-box in rule_based mode if omitted
copy .env.example .env
```

---

## Usage

### 1. Run a Natural-Language Goal (Live APIs)
```powershell
swasthsathi run "Research recent clinical evidence on Metformin and Vitamin B12 deficiency, check FDA warnings, and calculate eGFR for a 64 year old male with creatinine 1.4."
```

### 2. Demonstrate Induced Failure & Self-Correction
```powershell
swasthsathi run "Check FDA safety warnings for ibuprofen, find PubMed studies on GI risk, and compute BMI for 180 lbs and 175 cm." --simulate-failure "http_500:openfda_drug_lookup:always"
```

### 3. Generate All Submission Artifacts (3 Transcripts + Synthetic Traces + Monitoring Dashboard)
```powershell
swasthsathi demo --live --out-dir submission_artifacts
```

### 4. Run Synthetic Evaluation & Monitoring Only
```powershell
swasthsathi eval --offline --out-dir submission_artifacts
swasthsathi monitor --traces outputs/traces.jsonl --out-dir outputs
```

### 5. Run Tests
```powershell
pytest -v
```

---

## Single-Stack Web UI & Real-Time Error Monitoring (React TS + FastAPI)

SwasthSathi serves the **React + TypeScript** frontend (`frontend/dist`) directly from **FastAPI** on a single port (`8000`) — no separate Node gateway server required:

- **Agent Console**: Live visible planning trace, SSE step execution, fault injection, self-correction cards, and cited report.
- **Real-Time Monitoring & Error Finder**: Subscribes to `/api/monitoring/stream` (SSE), scans runtime traces (`outputs/traces.jsonl`), and runs live diagnostics across LLM, OpenFDA, PubMed, ClinicalTrials.gov, Clinical Calculator, and the UI bundle (`POST /api/diagnostics/scan`).

Start everything with **one command**:
```powershell
.\.venv\Scripts\python.exe -m uvicorn swasthsathi.api.server:app --host 127.0.0.1 --port 8000
```
Then open **`http://127.0.0.1:8000`** in your browser.

*(Optional: only if you edit React files inside `frontend/src/`, rebuild the bundle with `npm.cmd --prefix frontend run build`.)*
