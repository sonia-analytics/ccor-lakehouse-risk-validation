-- Governed BI/Semantic View: Single source of truth for Tableau / Power BI reporting
-- Governed BI/Semantic View: Single source of truth for Tableau / Power BI reporting
CREATE OR REPLACE VIEW vw_bi_ccor_risk_dashboard AS
SELECT
    as_of_date,
    business_line,
    counterparty_tier,
    record_count,
    ROUND(total_exposure::NUMERIC, 2) AS total_exposure,
    ROUND(total_expected_loss::NUMERIC, 2) AS total_expected_loss,
    ROUND(avg_pd_score::NUMERIC, 4) AS avg_pd_score,
    CASE
        WHEN total_exposure > 0
            THEN ROUND((total_expected_loss / total_exposure)::NUMERIC, 4)
        ELSE 0.0
    END AS loss_given_exposure_ratio,
    run_id
FROM gold_ccor_risk_summary;