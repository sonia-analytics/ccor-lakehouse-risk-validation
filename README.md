# CCOR Lakehouse & Risk Model Validation Framework

Reference implementation for a governed **Bronze / Silver / Gold** data lakehouse and risk model validation pipeline designed around **Critical Data Element (CDE) contracts**, **circuit-breaker quality gates**, **quarantine isolation**, **source-to-target reconciliation**, **column-level lineage**, **model validation audit logging**, and **governed BI reporting views**.

---

## Architecture & Governance Controls

* **Medallion Data Layers**
  * **Bronze (`bronze_risk_exposures`):** Captures raw ingested records along with run, source, and ingestion metadata.
  * **Quarantine (`quarantine_risk_exposures`):** Isolates records or batches that fail contract or domain rules so bad data never pollutes curated tables.
  * **Silver (`silver_risk_exposures`):** Enforces primary keys, type/domain rules, idempotent upserts, and expected loss calculation (`exposure_amount * pd_score * lgd_rate`).
  * **Gold (`gold_ccor_risk_summary` & `vw_bi_ccor_risk_dashboard`):** Aggregates risk metrics by date, business line, and counterparty tier, exposing a single governed view for BI tools.
* **Data Contracts & Circuit Breakers**
  * Validates schema fields, primary-key uniqueness/non-nullability, null-rate thresholds, and exposure/PD/LGD ranges against `contracts/risk_exposures_contract.json` before promotion.
  * Trips `CircuitBreakerTrippedError` and logs audit entries to `audit_validation_logs` when checks fail.
* **Reconciliation, Lineage & Model Validation**
  * Reconciles incoming counts and exposure totals against transformed rows in `audit_reconciliation_results`.
  * Records column-level derivation rules in `audit_column_lineage` and logs model/dataset metadata, portfolio metrics, and benchmark indicators via `src/model_validator.py`.

---

## Repository Structure

```text
ccor-lakehouse-risk-validation/
├── README.md
├── .gitignore
├── requirements.txt
├── contracts/
│   └── risk_exposures_contract.json
├── sql/
│   ├── 01_ddl_bronze_silver_gold.sql
│   └── 02_gold_semantic_views.sql
├── src/
│   ├── __init__.py
│   ├── pipeline_runner.py
│   ├── quality_gates.py
│   ├── lineage_tracker.py
│   ├── reconciliation.py
│   └── model_validator.py
└── tests/
    └── test_pipeline_controls.py

## Setup & Usage
1. PostgreSQL / pgAdmin Setup
Create a database named ccor_lakehouse_risk in pgAdmin.

Open Query Tool on ccor_lakehouse_risk and execute sql/01_ddl_bronze_silver_gold.sql (using PostgreSQL identity columns and types).

Execute sql/02_gold_semantic_views.sql (CREATE OR REPLACE VIEW vw_bi_ccor_risk_dashboard ...) to create the governed reporting view.

2. Python & Jupyter Notebook Workflow
Install dependencies:

Bash
pip install -r requirements.txt
Develop or inspect modules in Jupyter Notebook using %%writefile into src/ and tests/, and ensure src/__init__.py exists so from src.<module> import ... resolves from the project root.

3. Run Automated Tests
Bash
pytest -v

## Architectural Trade-Offs & Enterprise Scaling Notes
Batch vs. Real-Time: Scheduled/batch validation and reconciliation prioritize completeness, deterministic reruns, and auditability over sub-second latency.

Centralized Guardrails vs. Domain Execution: Shared contracts, lineage tracking, and reconciliation gates standardize risk controls while allowing domain-level pipeline ownership.

Prototype vs. Enterprise Bank Scale: This repository models core control mechanics locally; scaling to an enterprise bank environment adds broader upstream dependency management, formal change/access governance, role/masking enforcement, and multi-environment release gates.
