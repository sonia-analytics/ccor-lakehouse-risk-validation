import pytest

from src.pipeline_runner import run_lakehouse_pipeline
from src.quality_gates import CircuitBreakerTrippedError


def test_valid_batch_loads_and_reconciles(tmp_path):
    db_file = str(tmp_path / "lakehouse.db")
    records = [
        {
            "exposure_id": "EXP-101",
            "as_of_date": "2026-11-29",
            "business_line": "Commercial Banking",
            "counterparty_tier": "Tier-1",
            "exposure_amount": 1000000.0,
            "pd_score": 0.02,
            "lgd_rate": 0.45,
            "is_pii": False,
        },
        {
            "exposure_id": "EXP-102",
            "as_of_date": "2026-11-29",
            "business_line": "Commercial Banking",
            "counterparty_tier": "Tier-1",
            "exposure_amount": 500000.0,
            "pd_score": 0.01,
            "lgd_rate": 0.40,
            "is_pii": False,
        },
    ]
    result = run_lakehouse_pipeline(
        db_path=db_file,
        contract_path="contracts/risk_exposures_contract.json",
        ddl_path="sql/01_ddl_bronze_silver_gold.sql",
        views_path="sql/02_gold_semantic_views.sql",
        incoming_records=records,
        run_id="run-test-valid",
    )
    assert result["status"] == "SUCCESS"
    assert result["reconciled"] is True
    assert result["model_summary"]["total_expected_loss"] == 11000.0


def test_bad_batch_trips_circuit_breaker_and_quarantines(tmp_path):
    db_file = str(tmp_path / "lakehouse_bad.db")
    bad_records = [
        {
            "exposure_id": None,  # Violates non-null CDE contract
            "as_of_date": "2026-11-29",
            "business_line": "Commercial Banking",
            "counterparty_tier": "Tier-1",
            "exposure_amount": 250000.0,
            "pd_score": 0.03,
            "lgd_rate": 0.50,
            "is_pii": True,
        }
    ]
    with pytest.raises(CircuitBreakerTrippedError):
        run_lakehouse_pipeline(
            db_path=db_file,
            contract_path="contracts/risk_exposures_contract.json",
            ddl_path="sql/01_ddl_bronze_silver_gold.sql",
            views_path="sql/02_gold_semantic_views.sql",
            incoming_records=bad_records,
            run_id="run-test-bad",
        )
