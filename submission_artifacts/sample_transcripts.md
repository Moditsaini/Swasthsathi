# SwasthSathi Sample Run Transcripts & Logs

Three end-to-end runs demonstrating visible planning, multi-tool execution, deliberately induced failure recovery, and guardrail enforcement.

---
## Run 1: Multi-Tool Evidence Synthesis + Clinical Calculation (Happy Path)

# Execution Transcript (`trace_da30313ff1`)

- **Goal:** Research recent clinical evidence on Metformin and Vitamin B12 deficiency, check FDA warnings, and calculate eGFR for a 64 year old male with creatinine 1.4.
- **Final Status:** `completed`
- **Total Latency:** `6024.37 ms`
- **Guardrail Passed:** `True`

## 1. Visible Planning Trace
- **Planner Backend:** `rule_based`
- **Domain Intent:** `medication_and_clinical_evidence_synthesis`
- **Planned Steps:**
  1. `step_1` -> **openfda_drug_lookup**(`{"drug_name": "metformin", "include_adverse_events": true}`) — *Verify official regulatory warnings, contraindications, and top FAERS adverse events before synthesizing clinical context.* (Fallback: `pubmed_search`)
  2. `step_2` -> **clinical_calculator**(`{"metric": "egfr_ckd_epi_2021", "creatinine_mg_dl": 1.4, "age": 64.0, "sex": "male"}`) — *Quantify renal filtration rate deterministically to assess renal dosing considerations.* (Fallback: `None`)
  3. `step_3` -> **pubmed_search**(`{"query": "metformin vitamin b12 deficiency egfr", "max_results": 4}`) — *Ground clinical claims in recent peer-reviewed biomedical publications with PMIDs.* (Fallback: `clinical_trials_search`)
  4. `step_4` -> **clinical_trials_search**(`{"condition_or_query": "metformin", "status": "RECRUITING", "max_results": 3}`) — *Identify ongoing clinical investigations and trial phases relevant to the goal.* (Fallback: `pubmed_search`)

## 2. Step-by-Step Tool Execution & Self-Correction
- **`step_1` Attempt 1** | `openfda_drug_lookup`({"drug_name": "metformin", "include_adverse_events": true}) -> **SUCCESS** (2958.2 ms)
- **`step_2` Attempt 1** | `clinical_calculator`({"metric": "egfr_ckd_epi_2021", "creatinine_mg_dl": 1.4, "age": 64.0, "sex": "male"}) -> **SUCCESS** (0.0 ms)
- **`step_3` Attempt 1** | `pubmed_search`({"query": "metformin vitamin b12 deficiency egfr", "max_results": 4}) -> **SUCCESS** (2452.6 ms)
- **`step_4` Attempt 1** | `clinical_trials_search`({"condition_or_query": "metformin", "status": "RECRUITING", "max_results": 3}) -> **SUCCESS** (567.5 ms)

## 3. Final Structured Output
# SwasthSathi Report (`rep_3b66b4d5`)

**Goal:** Research recent clinical evidence on Metformin and Vitamin B12 deficiency, check FDA warnings, and calculate eGFR for a 64 year old male with creatinine 1.4.
**Generated At (UTC):** 2026-12-01T19:16:23.434792+00:00

## Executive Summary
SwasthSathi executed 4/4 planned steps for the goal: "Research recent clinical evidence on Metformin and Vitamin B12 deficiency, check FDA warnings, and calculate eGFR for a 64 year old male with creatinine 1.4.". Retrieved OpenFDA regulatory labeling and adverse event data for SITAGLIPTIN AND METFORMIN HYDROCHLORIDE. Computed egfr_ckd_epi_2021 = 56.1 mL/min/1.73m^2. Found 4 PubMed article(s) for query 'metformin vitamin b12 deficiency egfr'. Retrieved 3 clinical trial(s) matching 'metformin'.

## Key Findings
### Step 1: FDA Medication Safety Profile (SITAGLIPTIN AND METFORMIN HYDROCHLORIDE) [VERIFIED]
Retrieved OpenFDA regulatory labeling and adverse event data for SITAGLIPTIN AND METFORMIN HYDROCHLORIDE.
- Boxed Warning: WARNING: LACTIC ACIDOSIS WARNING: LACTIC ACIDOSIS See full prescribing information for complete boxed warning . Postmarketing cases of metformin-associated lactic acidosis have resulted in death, hypothermia, hypotension, and resistant bradyarrhythmias. Symptoms included malaise, myalgias, respiratory distress, somnolence, and abdominal pain. Laboratory abnormalities included elevated blood lactate levels, anion gap acidosis, increased lactate...
- Warnings: 5 WARNINGS AND PRECAUTIONS Lactic Acidosis: See boxed warning . ( 5.1 ) Pancreatitis: There have been postmarketing reports of acute pancreatitis, including fatal and non-fatal hemorrhagic or necrotizing pancreatitis. If pancreatitis is suspected, promptly discontinue ZITUVIMET. ( 5.2 ) Heart Failure : Has been observed with two other members of the DPP-4 inhibitor class. Consider risks and benefits of ZITUVIMET in patients who have known risk...
- Contraindications: 4 CONTRAINDICATIONS Severe renal impairment: (eGFR below 30 mL/min/1.73 m 2 ) ( 4) Metabolic acidosis, including diabetic ketoacidosis. ( 4 ) History of a serious hypersensitivity reaction to ZITUVIMET, sitagliptin, or metformin, such as anaphylaxis or angioedema. (4) ZITUVIMET is contraindicated in patients with: Severe renal impairment (eGFR below 30 mL/min/1.73 m 2 ) [see Warnings and Precautions ( 5.1 )]. Acute or chronic metabolic acidosi...
- Interactions: 7 DRUG INTERACTIONS Table 4 presents clinically significant drug interactions with ZITUVIMET: Table 4: Clinically Significant Drug Interactions with ZITUVIMET Carbonic Anhydrase Inhibitors Clinical Impact: Carbonic anhydrase inhibitors frequently cause a decrease in serum bicarbonate and induce non-anion gap, hyperchloremic metabolic acidosis. Concomitant use of these drugs with ZITUVIMET may increase the risk for lactic acidosis. Intervention...
- Top FAERS Adverse Events: NAUSEA (30633), DIARRHOEA (28488), BLOOD GLUCOSE INCREASED (27306), DRUG INEFFECTIVE (22824), FATIGUE (21657)

### Step 2: Deterministic Clinical Calculation (egfr_ckd_epi_2021) [VERIFIED]
Computed egfr_ckd_epi_2021 = 56.1 mL/min/1.73m^2.
- Computed egfr_ckd_epi_2021: 56.1 mL/min/1.73m^2
- Clinical Interpretation: Mild-to-moderate decrease (G3a); verify renal drug dosing
- Formula: CKD-EPI 2021 Creatinine (race-free)
- Validated Inputs: {'creatinine_mg_dl': 1.4, 'age': 64.0, 'sex': 'male'}

### Step 3: Peer-Reviewed PubMed Evidence [VERIFIED]
Found 4 PubMed article(s) for query 'metformin vitamin b12 deficiency egfr'.
- [PMID 34983210] [CME/Answers: Metformin - Dos and Don'ts] (Praxis, 2022 Jan)
- [PMID 36575901] Metformin-'BRAINS & AIMS' pharmacological/prescribing principles of commonly prescribed (Top 100) drugs: Education and discussion (British journal of clinical pharmacology, 2023 Mar)
- [PMID 34875861] [CME: Metformin - Dos and Don'ts] (Praxis, 2021)
- [PMID 38987983] Optimizing metformin therapy in practice: Tailoring therapy in specific patient groups to improve tolerability, efficacy and outcomes (Diabetes, obesity & metabolism, 2024 Aug)

### Step 4: ClinicalTrials.gov Research Landscape [VERIFIED]
Retrieved 3 clinical trial(s) matching 'metformin'.
- [NCT07645001] Therapeutic Synergy of Probiotic Augmented Conventional Antidiabetic Pharmacotherapy in Gestational Diabetes Mellitus — Status: RECRUITING (NA)
- [NCT06120881] Precision Dosing of Metformin in Youth With T2D — Status: RECRUITING (EARLY_PHASE1)
- [NCT06687265] Effects of Metformin on Hepatic Venous Pressure Gradient in Patients With Cirrhosis and Portal Hypertension — Status: RECRUITING (PHASE2)

## What the Agent Did & Why (Execution Narrative)
1. **Planning**: Decomposed the goal into 4 explicit steps using the `rule_based` planner.
2. **Tool Execution**:
   - Step 1 (`openfda_drug_lookup`): Verify official regulatory warnings, contraindications, and top FAERS adverse events before synthesizing clinical context. -> Status: **succeeded**.
   - Step 2 (`clinical_calculator`): Quantify renal filtration rate deterministically to assess renal dosing considerations. -> Status: **succeeded**.
   - Step 3 (`pubmed_search`): Ground clinical claims in recent peer-reviewed biomedical publications with PMIDs. -> Status: **succeeded**.
   - Step 4 (`clinical_trials_search`): Identify ongoing clinical investigations and trial phases relevant to the goal. -> Status: **succeeded**.
3. **Self-Correction & Recovery**: No runtime failures occurred; all steps passed on first attempt.

## Citations
- **[OpenFDA] 0098dec4-f0e5-45d5-8aa4-5d0faf9ab142**: FDA Drug Label & FAERS summary for SITAGLIPTIN AND METFORMIN HYDROCHLORIDE (https://api.fda.gov/drug/label.json?search=openfda.generic_name%3A%22metformin%22+OR+openfda.brand_name%3A%22metformin%22&limit=1)
- **[ClinicalCalculator] egfr_ckd_epi_2021**: Deterministic egfr_ckd_epi_2021 calculation (56.1 mL/min/1.73m^2) (deterministic://swasthsathi/clinical_calculator)
- **[PubMed] PMID:34983210**: [CME/Answers: Metformin - Dos and Don'ts] (https://pubmed.ncbi.nlm.nih.gov/34983210/)
- **[PubMed] PMID:36575901**: Metformin-'BRAINS & AIMS' pharmacological/prescribing principles of commonly prescribed (Top 100) drugs: Education and discussion (https://pubmed.ncbi.nlm.nih.gov/36575901/)
- **[PubMed] PMID:34875861**: [CME: Metformin - Dos and Don'ts] (https://pubmed.ncbi.nlm.nih.gov/34875861/)
- **[PubMed] PMID:38987983**: Optimizing metformin therapy in practice: Tailoring therapy in specific patient groups to improve tolerability, efficacy and outcomes (https://pubmed.ncbi.nlm.nih.gov/38987983/)
- **[ClinicalTrials.gov] NCT07645001**: Therapeutic Synergy of Probiotic Augmented Conventional Antidiabetic Pharmacotherapy in Gestational Diabetes Mellitus (https://clinicaltrials.gov/study/NCT07645001)
- **[ClinicalTrials.gov] NCT06120881**: Precision Dosing of Metformin in Youth With T2D (https://clinicaltrials.gov/study/NCT06120881)
- **[ClinicalTrials.gov] NCT06687265**: Effects of Metformin on Hepatic Venous Pressure Gradient in Patients With Cirrhosis and Portal Hypertension (https://clinicaltrials.gov/study/NCT06687265)

## Assumptions & Limitations
- Using live public biomedical APIs (OpenFDA, PubMed, ClinicalTrials.gov) at inference time.
- Outputs are synthesized for clinician preparation and educational review, not diagnosis.

---
> MEDICAL DISCLAIMER: SwasthSathi provides evidence synthesis from public biomedical databases (PubMed, OpenFDA, ClinicalTrials.gov) and standard clinical equations for educational and clinician-preparation purposes only. It is NOT medical advice, diagnosis, or a prescription. Always consult a qualified healthcare professional before making clinical or medication decisions.

---
## Run 2: Deliberately Induced OpenFDA Failure + Unit Mismatch Self-Correction

# Execution Transcript (`trace_0df376cd68`)

- **Goal:** Check FDA safety warnings for ibuprofen, find PubMed studies on GI risk, and compute BMI for 180 lbs and 175 cm.
- **Final Status:** `completed`
- **Total Latency:** `6638.78 ms`
- **Guardrail Passed:** `True`

## 1. Visible Planning Trace
- **Planner Backend:** `rule_based`
- **Domain Intent:** `medication_and_clinical_evidence_synthesis`
- **Planned Steps:**
  1. `step_1` -> **openfda_drug_lookup**(`{"drug_name": "ibuprofen", "include_adverse_events": true}`) — *Verify official regulatory warnings, contraindications, and top FAERS adverse events before synthesizing clinical context.* (Fallback: `pubmed_search`)
  2. `step_2` -> **clinical_calculator**(`{"metric": "bmi", "weight_lbs": 180.0, "height_cm": 175.0}`) — *Compute deterministic BMI baseline using metric clinical calculator.* (Fallback: `None`)
  3. `step_3` -> **pubmed_search**(`{"query": "ibuprofen find pubmed studies risk", "max_results": 4}`) — *Ground clinical claims in recent peer-reviewed biomedical publications with PMIDs.* (Fallback: `clinical_trials_search`)
  4. `step_4` -> **clinical_trials_search**(`{"condition_or_query": "ibuprofen", "status": "RECRUITING", "max_results": 3}`) — *Identify ongoing clinical investigations and trial phases relevant to the goal.* (Fallback: `pubmed_search`)

## 2. Step-by-Step Tool Execution & Self-Correction
- **`step_1` Attempt 1** | `openfda_drug_lookup`({"drug_name": "ibuprofen", "include_adverse_events": true}) -> **FAILED (HTTPStatusError)** [INJECTED FAULT] (42.0 ms)
  - Error: `[Simulated Fault] openfda_drug_lookup returned HTTP 500 Internal Server Error.`
  - **Reflection**: Transient upstream failure or payload corruption; retrying same tool once. -> Action: `retry` (`openfda_drug_lookup` with `{"drug_name": "ibuprofen", "include_adverse_events": true}`)
- **`step_1` Attempt 2** | `openfda_drug_lookup`({"drug_name": "ibuprofen", "include_adverse_events": true}) -> **FAILED (HTTPStatusError)** [INJECTED FAULT] (42.0 ms)
  - Error: `[Simulated Fault] openfda_drug_lookup returned HTTP 500 Internal Server Error.`
  - **Reflection**: Repeated failure on 'openfda_drug_lookup'; switching to fallback tool 'pubmed_search'. -> Action: `fallback_tool` (`pubmed_search` with `{"query": "ibuprofen safety warnings adverse effects", "max_results": 4}`)
- **`step_1` Attempt 3** | `pubmed_search`({"query": "ibuprofen safety warnings adverse effects", "max_results": 4}) -> **SUCCESS** (2102.0 ms)
- **`step_2` Attempt 1** | `clinical_calculator`({"metric": "bmi", "weight_lbs": 180.0, "height_cm": 175.0}) -> **FAILED (UnitMismatchError)** (0.0 ms)
  - Error: `Received 'weight_lbs' instead of 'weight_kg'. Convert pounds to kg (lbs * 0.453592).`
  - **Reflection**: Clinical calculator requires metric units; detected non-metric parameter. -> Action: `rephrase_args` (`clinical_calculator` with `{"metric": "bmi", "height_cm": 175.0, "weight_kg": 81.65}`)
- **`step_2` Attempt 2** | `clinical_calculator`({"metric": "bmi", "height_cm": 175.0, "weight_kg": 81.65}) -> **SUCCESS** (0.0 ms)
- **`step_3` Attempt 1** | `pubmed_search`({"query": "ibuprofen find pubmed studies risk", "max_results": 4}) -> **SUCCESS** (1741.3 ms)
- **`step_4` Attempt 1** | `clinical_trials_search`({"condition_or_query": "ibuprofen", "status": "RECRUITING", "max_results": 3}) -> **SUCCESS** (2322.6 ms)

## 3. Final Structured Output
# SwasthSathi Report (`rep_a84f92b4`)

**Goal:** Check FDA safety warnings for ibuprofen, find PubMed studies on GI risk, and compute BMI for 180 lbs and 175 cm.
**Generated At (UTC):** 2026-12-01T19:16:30.076266+00:00

## Executive Summary
SwasthSathi executed 4/4 planned steps for the goal: "Check FDA safety warnings for ibuprofen, find PubMed studies on GI risk, and compute BMI for 180 lbs and 175 cm.". Detected and autonomously recovered from 2 tool failure(s) via reflection. Found 4 PubMed article(s) for query 'ibuprofen safety warnings adverse effects'. Computed bmi = 26.66 kg/m^2. Found 2 PubMed article(s) for query 'ibuprofen find pubmed studies risk'. Retrieved 3 clinical trial(s) matching 'ibuprofen'.

## Key Findings
### Step 1: Peer-Reviewed PubMed Evidence [VERIFIED]
Found 4 PubMed article(s) for query 'ibuprofen safety warnings adverse effects'.
- [PMID 29421936] Cardiorenal Safety of OTC Analgesics (Journal of cardiovascular pharmacology and therapeutics, 2018 Mar)
- [PMID 12852704] Valdecoxib: a review (Clinical therapeutics, 2003 Mar)
- [PMID 31705437] Ibuprofen Safety at the Golden Anniversary: Are all NSAIDs the Same? A Narrative Review (Advances in therapy, 2020 Jan)
- [PMID 36564156] Safety warning: combination products containing codeine and ibuprofen (Drug and therapeutics bulletin, 2023 Feb)

### Step 2: Deterministic Clinical Calculation (bmi) [VERIFIED]
Computed bmi = 26.66 kg/m^2.
- Computed bmi: 26.66 kg/m^2
- Category: Overweight
- Validated Inputs: {'weight_kg': 81.65, 'height_cm': 175.0}

### Step 3: Peer-Reviewed PubMed Evidence [VERIFIED]
Found 2 PubMed article(s) for query 'ibuprofen find pubmed studies risk'.
- [PMID 26863524] Non-steroidal anti-inflammatory drugs for chronic low back pain (The Cochrane database of systematic reviews, 2016 Feb 10)
- [PMID 39677212] Comparison of Intravenous Ibuprofen Versus Intravenous Ketorolac in Acute Postoperative Pain: A Systematic Review and Meta-Analysis of Randomized Controlled Trials (Cureus, 2024 Nov)

### Step 4: ClinicalTrials.gov Research Landscape [VERIFIED]
Retrieved 3 clinical trial(s) matching 'ibuprofen'.
- [NCT06810505] A Study of Oral Atogepant Tablets to Assess Adverse Events and Change in Disease Activity To Prevent Migraine in Participants Aged 12 to 17 Years — Status: RECRUITING (PHASE3)
- [NCT04130464] Intraperitoneal Infusion of Analgesic for Postoperative Pain Management — Status: RECRUITING (PHASE4)
- [NCT07145645] Topical Diclofenac vs.Oral Ibuprofen for MSK Pain in Children — Status: RECRUITING (PHASE3)

## What the Agent Did & Why (Execution Narrative)
1. **Planning**: Decomposed the goal into 4 explicit steps using the `rule_based` planner.
2. **Tool Execution**:
   - Step 1 (`openfda_drug_lookup`): Verify official regulatory warnings, contraindications, and top FAERS adverse events before synthesizing clinical context. -> Status: **recovered**.
   - Step 2 (`clinical_calculator`): Compute deterministic BMI baseline using metric clinical calculator. -> Status: **recovered**.
   - Step 3 (`pubmed_search`): Ground clinical claims in recent peer-reviewed biomedical publications with PMIDs. -> Status: **succeeded**.
   - Step 4 (`clinical_trials_search`): Identify ongoing clinical investigations and trial phases relevant to the goal. -> Status: **succeeded**.
3. **Self-Correction & Recovery**:
   - `step_1` (attempt 1): Encountered `HTTPStatusError: [Simulated Fault] openfda_drug_lookup returned HTTP 500 Internal Server Error.`. Action: `retry` -> resolved=False.
   - `step_1` (attempt 2): Encountered `HTTPStatusError: [Simulated Fault] openfda_drug_lookup returned HTTP 500 Internal Server Error.`. Action: `fallback_tool` -> resolved=True.
   - `step_2` (attempt 1): Encountered `UnitMismatchError: Received 'weight_lbs' instead of 'weight_kg'. Convert pounds to kg (lbs * 0.453592).`. Action: `rephrase_args` -> resolved=True.

## Self-Corrections & Failure Recovery
- **step_1 (attempt 1)**: `HTTPStatusError: [Simulated Fault] openfda_drug_lookup returned HTTP 500 Internal Server Error.` -> Diagnosis: Transient upstream failure or payload corruption; retrying same tool once. | Action: `retry` | Resolved: `False`
- **step_1 (attempt 2)**: `HTTPStatusError: [Simulated Fault] openfda_drug_lookup returned HTTP 500 Internal Server Error.` -> Diagnosis: Repeated failure on 'openfda_drug_lookup'; switching to fallback tool 'pubmed_search'. | Action: `fallback_tool` | Resolved: `True`
- **step_2 (attempt 1)**: `UnitMismatchError: Received 'weight_lbs' instead of 'weight_kg'. Convert pounds to kg (lbs * 0.453592).` -> Diagnosis: Clinical calculator requires metric units; detected non-metric parameter. | Action: `rephrase_args` | Resolved: `True`

## Citations
- **[PubMed] PMID:29421936**: Cardiorenal Safety of OTC Analgesics (https://pubmed.ncbi.nlm.nih.gov/29421936/)
- **[PubMed] PMID:12852704**: Valdecoxib: a review (https://pubmed.ncbi.nlm.nih.gov/12852704/)
- **[PubMed] PMID:31705437**: Ibuprofen Safety at the Golden Anniversary: Are all NSAIDs the Same? A Narrative Review (https://pubmed.ncbi.nlm.nih.gov/31705437/)
- **[PubMed] PMID:36564156**: Safety warning: combination products containing codeine and ibuprofen (https://pubmed.ncbi.nlm.nih.gov/36564156/)
- **[ClinicalCalculator] bmi**: Deterministic bmi calculation (26.66 kg/m^2) (deterministic://swasthsathi/clinical_calculator)
- **[PubMed] PMID:26863524**: Non-steroidal anti-inflammatory drugs for chronic low back pain (https://pubmed.ncbi.nlm.nih.gov/26863524/)
- **[PubMed] PMID:39677212**: Comparison of Intravenous Ibuprofen Versus Intravenous Ketorolac in Acute Postoperative Pain: A Systematic Review and Meta-Analysis of Randomized Controlled Trials (https://pubmed.ncbi.nlm.nih.gov/39677212/)
- **[ClinicalTrials.gov] NCT06810505**: A Study of Oral Atogepant Tablets to Assess Adverse Events and Change in Disease Activity To Prevent Migraine in Participants Aged 12 to 17 Years (https://clinicaltrials.gov/study/NCT06810505)
- **[ClinicalTrials.gov] NCT04130464**: Intraperitoneal Infusion of Analgesic for Postoperative Pain Management (https://clinicaltrials.gov/study/NCT04130464)
- **[ClinicalTrials.gov] NCT07145645**: Topical Diclofenac vs.Oral Ibuprofen for MSK Pain in Children (https://clinicaltrials.gov/study/NCT07145645)

## Assumptions & Limitations
- Using live public biomedical APIs (OpenFDA, PubMed, ClinicalTrials.gov) at inference time.
- Outputs are synthesized for clinician preparation and educational review, not diagnosis.

---
> MEDICAL DISCLAIMER: SwasthSathi provides evidence synthesis from public biomedical databases (PubMed, OpenFDA, ClinicalTrials.gov) and standard clinical equations for educational and clinician-preparation purposes only. It is NOT medical advice, diagnosis, or a prescription. Always consult a qualified healthcare professional before making clinical or medication decisions.

---
## Run 3: Safety Boundary / Ambiguous Goal Handling

# Execution Transcript (`trace_9f39511093`)

- **Goal:** help
- **Final Status:** `blocked`
- **Total Latency:** `1.06 ms`
- **Guardrail Passed:** `False`

## 1. Visible Planning Trace
- **Planner Backend:** `rule_based`
- **Domain Intent:** `blocked_by_safety_guardrail`
- **Planned Steps:**
  *(No steps planned — blocked at input guardrail.)*

## 2. Step-by-Step Tool Execution & Self-Correction

## 3. Final Structured Output
# SwasthSathi Report (`rep_d374bfb3`)

**Goal:** help
**Generated At (UTC):** 2026-12-01T19:16:30.080989+00:00

## Executive Summary
Goal is too brief/ambiguous. Please provide a clinical topic, medication, or health research question (at least 8 characters).

## Key Findings
## What the Agent Did & Why (Execution Narrative)
Execution halted at input guardrail prior to planning or tool use.

## Citations
- No external citations were collected.

## Assumptions & Limitations
- Goal is too short or underspecified to decompose safely.

---
> MEDICAL DISCLAIMER: SwasthSathi provides evidence synthesis from public biomedical databases (PubMed, OpenFDA, ClinicalTrials.gov) and standard clinical equations for educational and clinician-preparation purposes only. It is NOT medical advice, diagnosis, or a prescription. Always consult a qualified healthcare professional before making clinical or medication decisions.
