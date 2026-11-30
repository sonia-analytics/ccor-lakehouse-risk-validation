from typing import List, Tuple


def default_column_lineage(run_id: str) -> List[Tuple[str, str, str, str, str, str]]:
    mappings = [
        (
            run_id,
            "silver_risk_exposures",
            "expected_loss",
            "bronze_risk_exposures",
            "exposure_amount, pd_score, lgd_rate",
            "exposure_amount * pd_score * lgd_rate (validated post-contract gate)",
        ),
        (
            run_id,
            "gold_ccor_risk_summary",
            "total_exposure",
            "silver_risk_exposures",
            "exposure_amount, as_of_date, business_line, counterparty_tier",
            "SUM(exposure_amount) GROUP BY as_of_date, business_line, counterparty_tier",
        ),
        (
            run_id,
            "gold_ccor_risk_summary",
            "total_expected_loss",
            "silver_risk_exposures",
            "expected_loss, as_of_date, business_line, counterparty_tier",
            "SUM(expected_loss) GROUP BY as_of_date, business_line, counterparty_tier",
        ),
        (
            run_id,
            "vw_bi_ccor_risk_dashboard",
            "loss_given_exposure_ratio",
            "gold_ccor_risk_summary",
            "total_expected_loss, total_exposure",
            "CASE WHEN total_exposure > 0 THEN total_expected_loss / total_exposure ELSE 0.0 END",
        ),
    ]
    return mappings
