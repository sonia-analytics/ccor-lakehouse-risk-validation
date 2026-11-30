from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple


class CircuitBreakerTrippedError(RuntimeError):
    """Raised when a pre-load data quality gate trips and halts promotion."""


def evaluate_contract_gate(
    records: List[Dict[str, Any]], contract: Dict[str, Any]
) -> Tuple[bool, List[str]]:
    failures: List[str] = []
    min_rows = contract.get("min_row_count", 1)
    if len(records) < min_rows:
        failures.append(f"Row count {len(records)} below minimum {min_rows}")
        return False, failures

    required_cols = contract.get("required_columns", {})
    max_null_rates = contract.get("max_null_rates", {})
    pk_cols = contract.get("primary_keys", [])

    # Schema presence check
    sample_keys = set(records[0].keys())
    missing_cols = [col for col in required_cols if col not in sample_keys]
    if missing_cols:
        failures.append(f"Missing required columns: {missing_cols}")
        return False, failures

    # Primary key uniqueness & non-null check
    seen_pks = set()
    for idx, row in enumerate(records):
        pk_val = tuple(row.get(k) for k in pk_cols)
        if any(v is None or str(v).strip() == "" for v in pk_val):
            failures.append(f"Null/empty primary key at row {idx}: {pk_val}")
        elif pk_val in seen_pks:
            failures.append(f"Duplicate primary key at row {idx}: {pk_val}")
        seen_pks.add(pk_val)

    # Null rate threshold check
    total_rows = len(records)
    for col, max_rate in max_null_rates.items():
        null_count = sum(
            1 for r in records if r.get(col) is None or str(r.get(col)).strip() == ""
        )
        null_rate = null_count / total_rows
        if null_rate > max_rate:
            failures.append(
                f"Column '{col}' null rate {null_rate:.4f} exceeds max {max_rate:.4f}"
            )

    # Domain range check for PD and LGD
    for idx, row in enumerate(records):
        pd = row.get("pd_score")
        lgd = row.get("lgd_rate")
        exp = row.get("exposure_amount")
        if pd is not None and not (0.0 <= float(pd) <= 1.0):
            failures.append(f"Row {idx} pd_score out of [0, 1]: {pd}")
        if lgd is not None and not (0.0 <= float(lgd) <= 1.0):
            failures.append(f"Row {idx} lgd_rate out of [0, 1]: {lgd}")
        if exp is not None and float(exp) < 0.0:
            failures.append(f"Row {idx} negative exposure_amount: {exp}")

    return len(failures) == 0, failures


def build_validation_log_entry(
    run_id: str, gate_name: str, passed: bool, reasons: List[str]
) -> Tuple[str, str, str, str, str]:
    now_iso = datetime.now(timezone.utc).isoformat()
    status = "PASSED" if passed else "CIRCUIT_BREAKER_TRIPPED"
    details = "All contract and CDE checks passed." if passed else "; ".join(reasons)
    return (run_id, gate_name, status, details, now_iso)
