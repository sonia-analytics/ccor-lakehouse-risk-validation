-- Bronze: Immutable raw ingestion records with run & source metadata
CREATE TABLE IF NOT EXISTS bronze_risk_exposures (
    run_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    ingested_at TEXT NOT NULL,
    exposure_id TEXT,
    as_of_date TEXT,
    business_line TEXT,
    counterparty_tier TEXT,
    exposure_amount REAL,
    pd_score REAL,
    lgd_rate REAL,
    is_pii INTEGER
);

-- Quarantine table: Captures failed batches/rows without polluting curated layers
CREATE TABLE IF NOT EXISTS quarantine_risk_exposures (
    quarantine_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id TEXT NOT NULL,
    failed_gate TEXT NOT NULL,
    failure_reason TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    quarantined_at TEXT NOT NULL
);

-- Silver: Standardized & validated conformed layer (3NF-aligned core entity)
CREATE TABLE IF NOT EXISTS silver_risk_exposures (
    exposure_id TEXT NOT NULL,
    as_of_date TEXT NOT NULL,
    business_line TEXT NOT NULL,
    counterparty_tier TEXT NOT NULL,
    exposure_amount REAL NOT NULL,
    pd_score REAL NOT NULL,
    lgd_rate REAL NOT NULL,
    expected_loss REAL NOT NULL,
    run_id TEXT NOT NULL,
    PRIMARY KEY (exposure_id, as_of_date)
);

-- Gold: Curated risk metric aggregation table
CREATE TABLE IF NOT EXISTS gold_ccor_risk_summary (
    as_of_date TEXT NOT NULL,
    business_line TEXT NOT NULL,
    counterparty_tier TEXT NOT NULL,
    record_count INTEGER NOT NULL,
    total_exposure REAL NOT NULL,
    total_expected_loss REAL NOT NULL,
    avg_pd_score REAL NOT NULL,
    run_id TEXT NOT NULL,
    PRIMARY KEY (as_of_date, business_line, counterparty_tier)
);

-- Audit & lineage evidence tables
CREATE TABLE IF NOT EXISTS audit_validation_logs (
    run_id TEXT NOT NULL,
    gate_name TEXT NOT NULL,
    status TEXT NOT NULL,
    details TEXT NOT NULL,
    checked_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_column_lineage (
    run_id TEXT NOT NULL,
    target_table TEXT NOT NULL,
    target_column TEXT NOT NULL,
    source_tables TEXT NOT NULL,
    source_columns TEXT NOT NULL,
    transformation_rule TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_reconciliation_results (
    run_id TEXT NOT NULL,
    as_of_date TEXT NOT NULL,
    source_count INTEGER NOT NULL,
    target_count INTEGER NOT NULL,
    source_total_exposure REAL NOT NULL,
    target_total_exposure REAL NOT NULL,
    reconciled INTEGER NOT NULL,
    checked_at TEXT NOT NULL
);