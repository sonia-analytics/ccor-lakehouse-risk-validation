from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple


def reconcile_batch(
    run_id: str,
    as_of_date: str,
    source_records: List[Dict[str, Any]],
    silver_rows: List[Dict[str, Any]],
    tolerance: float = 1e-6,
) -> Tuple[bool, Tuple[str, str, int, int, float, float, int, str]]:
    src_count = len(source_records)
    tgt_count = len(silver_rows)
    src_total = sum(float(r["exposure_amount"]) for r in source_records)
    tgt_total = sum(float(r["exposure_amount"]) for r in silver_rows)

    is_match = (src_count == tgt_count) and (abs(src_total - tgt_total) <= tolerance)
    now_iso = datetime.now(timezone.utc).isoformat()
    row = (
        run_id,
        as_of_date,
        src_count,
        tgt_count,
        round(src_total, 6),
        round(tgt_total, 6),
        1 if is_match else 0,
        now_iso,
    )
    return is_match, row
