import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List

from src.lineage_tracker import default_column_lineage
from src.model_validator import validate_risk_model_outputs
from src.quality_gates import (
    CircuitBreakerTrippedError,
    build_validation_log_entry,
    evaluate_contract_gate,
)
from src.reconciliation import reconcile_batch


def run_lakehouse_pipeline(
    db_path: str,
    contract_path: str,
    ddl_path: str,
    views_path: str,
    incoming_records: List[Dict[str, Any]],
    run_id: str = "run-20261129-001",
) -> Dict[str, Any]:
    contract = json.loads(Path(contract_path).read_text(encoding="utf-8"))
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(Path(ddl_path).read_text(encoding="utf-8"))
        conn.executescript(Path(views_path).read_text(encoding="utf-8"))

        # 1. Bronze: Always land immutable raw records + metadata
        for r in incoming_records:
            conn.execute(
                """
                INSERT INTO bronze_risk_exposures (
                    run_id, source_system, ingested_at, exposure_id, as_of_date,
                    business_line, counterparty_tier, exposure_amount, pd_score,
                    lgd_rate, is_pii
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    "CORE_RISK_FEED",
                    "2026-11-29T21:00:00Z",
                    r.get("exposure_id"),
                    r.get("as_of_date"),
                    r.get("business_line"),
                    r.get("counterparty_tier"),
                    r.get("exposure_amount"),
                    r.get("pd_score"),
                    r.get("lgd_rate"),
                    1 if r.get("is_pii") else 0,
                ),
            )

        # 2. Pre-load quality gate & circuit breaker
        passed, reasons = evaluate_contract_gate(incoming_records, contract)
        log_entry = build_validation_log_entry(run_id, "cde_contract_gate", passed, reasons)
        conn.execute(
            """
            INSERT INTO audit_validation_logs (run_id, gate_name, status, details, checked_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            log_entry,
        )

        if not passed:
            for r in incoming_records:
                conn.execute(
                    """
                    INSERT INTO quarantine_risk_exposures (
                        run_id, failed_gate, failure_reason, payload_json, quarantined_at
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        "cde_contract_gate",
                        "; ".join(reasons),
                        json.dumps(r),
                        "2026-11-29T21:00:05Z",
                    ),
                )
            conn.commit()
            raise CircuitBreakerTrippedError(f"Circuit breaker tripped: {reasons}")

        # 3. Silver: Idempotent upsert into conformed table
        silver_rows: List[Dict[str, Any]] = []
        for r in incoming_records:
            exp_amt = float(r["exposure_amount"])
            pd = float(r["pd_score"])
            lgd = float(r["lgd_rate"])
            el = round(exp_amt * pd * lgd, 6)
            silver_row = {
                "exposure_id": r["exposure_id"],
                "as_of_date": r["as_of_date"],
                "business_line": r["business_line"],
                "counterparty_tier": r["counterparty_tier"],
                "exposure_amount": exp_amt,
                "pd_score": pd,
                "lgd_rate": lgd,
                "expected_loss": el,
                "run_id": run_id,
            }
            silver_rows.append(silver_row)
            conn.execute(
                """
                INSERT INTO silver_risk_exposures (
                    exposure_id, as_of_date, business_line, counterparty_tier,
                    exposure_amount, pd_score, lgd_rate, expected_loss, run_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(exposure_id, as_of_date) DO UPDATE SET
                    business_line = excluded.business_line,
                    counterparty_tier = excluded.counterparty_tier,
                    exposure_amount = excluded.exposure_amount,
                    pd_score = excluded.pd_score,
                    lgd_rate = excluded.lgd_rate,
                    expected_loss = excluded.expected_loss,
                    run_id = excluded.run_id
                """,
                (
                    silver_row["exposure_id"],
                    silver_row["as_of_date"],
                    silver_row["business_line"],
                    silver_row["counterparty_tier"],
                    silver_row["exposure_amount"],
                    silver_row["pd_score"],
                    silver_row["lgd_rate"],
                    silver_row["expected_loss"],
                    silver_row["run_id"],
                ),
            )

        # 4. Reconciliation check
        as_of_date = incoming_records[0]["as_of_date"]
        reconciled, recon_row = reconcile_batch(run_id, as_of_date, incoming_records, silver_rows)
        conn.execute(
            """
            INSERT INTO audit_reconciliation_results (
                run_id, as_of_date, source_count, target_count,
                source_total_exposure, target_total_exposure, reconciled, checked_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            recon_row,
        )
        if not reconciled:
            conn.commit()
            raise CircuitBreakerTrippedError("Reconciliation mismatch between source and silver.")

        # 5. Gold aggregation + lineage + model validation evidence
        conn.execute("DELETE FROM gold_ccor_risk_summary WHERE as_of_date = ?", (as_of_date,))
        conn.execute(
            """
            INSERT INTO gold_ccor_risk_summary (
                as_of_date, business_line, counterparty_tier, record_count,
                total_exposure, total_expected_loss, avg_pd_score, run_id
            )
            SELECT
                as_of_date,
                business_line,
                counterparty_tier,
                COUNT(*),
                SUM(exposure_amount),
                SUM(expected_loss),
                AVG(pd_score),
                ?
            FROM silver_risk_exposures
            WHERE as_of_date = ?
            GROUP BY as_of_date, business_line, counterparty_tier
            """,
            (run_id, as_of_date),
        )

        for lineage_row in default_column_lineage(run_id):
            conn.execute(
                """
                INSERT INTO audit_column_lineage (
                    run_id, target_table, target_column, source_tables,
                    source_columns, transformation_rule
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                lineage_row,
            )

        model_summary = validate_risk_model_outputs(incoming_records)
        conn.commit()
        return {
            "status": "SUCCESS",
            "run_id": run_id,
            "reconciled": reconciled,
            "model_summary": model_summary,
        }
    finally:
        conn.close()
