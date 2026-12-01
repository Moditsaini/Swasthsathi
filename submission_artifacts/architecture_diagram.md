# SwasthSathi Architecture Diagram

## End-to-End Agentic Control Flow & Observability Loop

```mermaid
flowchart TD
    User["User Goal (CLI / Natural Language)"] --> Guard["Safety Guardrail (Emergency Red-Flags & Scope Check)"]
    Guard -->|"Blocked"| Blocked["Safe Refusal + Guidance"]
    Guard -->|"Allowed"| Planner["Planner Module (Visible ExecutionPlan)"]

    Planner --> Logger["Structured Telemetry & Transcript Logger"]
    Planner --> Orchestrator["Step-by-Step Orchestrator"]

    Orchestrator --> FaultInj["FaultInjector (Controlled Failure Testing)"]
    FaultInj --> Registry["Tool Registry & Router"]

    Registry --> T1["OpenFDA Drug API (Labels & FAERS)"]
    Registry --> T2["NCBI PubMed E-Utilities API"]
    Registry --> T3["ClinicalTrials.gov v2 API"]
    Registry --> T4["Clinical Calculator (BMI, CKD-EPI 2021 eGFR, CrCl, BSA)"]

    T1 --> Validator["ToolResult Validator"]
    T2 --> Validator
    T3 --> Validator
    T4 --> Validator

    Validator -->|"Success"| Evidence["Verified Evidence Store"]
    Validator -->|"Failure / Unit Mismatch / Timeout"| Reflector["Reflector (Diagnose & Recover)"]

    Reflector -->|"Retry / Rephrase Args / Fallback Tool"| Orchestrator
    Reflector -->|"Unrecoverable"| Partial["Graceful Degradation Record"]

    Evidence --> Synthesizer["Structured Report Synthesizer"]
    Partial --> Synthesizer
    Synthesizer --> Outputs["FinalHealthReport (JSON + Markdown + Citations + Disclaimer)"]

    Logger --> EvalSuite["Synthetic Labeled Trace Generator"]
    EvalSuite --> Detector["TraceAnomalyDetector"]
    Detector --> Dashboard["Monitoring Report & HTML Dashboard (Precision / Recall / F1)"]
```
