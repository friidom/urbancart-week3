"""T7: the daily report that operations reads every morning."""
from __future__ import annotations

import datetime as dt


def build_report(conn, business_date: dt.date, expected: list[str], files: dict) -> dict:
    """T7. The report dict of DATASET.md §5."""
    with conn.cursor() as cur:
        cur.execute(
            """SELECT store_id FROM urbancart.load_audit
               WHERE business_date = %s ORDER BY store_id""",
            (business_date,),
        )
        loaded = [row[0] for row in cur.fetchall()]

        cur.execute(
            """SELECT coalesce(sum(rows_loaded), 0), coalesce(sum(rows_rejected), 0),
                      coalesce(sum(duplicates), 0)
               FROM urbancart.load_audit WHERE business_date = %s""",
            (business_date,),
        )
        rows_loaded, rows_rejected, duplicates = cur.fetchone()

        cur.execute(
            """SELECT reason, count(*)
            FROM urbancart.rejects
            WHERE business_date = %s 
            GROUP BY reason 
            ORDER BY reason""",
            (business_date,),
        )
        rejects_by_reason = dict(cur.fetchall())

        cur.execute(
            """SELECT coalesce(sum(net_amount), 0)
               FROM urbancart.daily_store_sales WHERE business_date = %s""",
            (business_date,),
        )
        net_amount = cur.fetchone()[0]
    conn.commit()  # end the read transaction

    missing = []
    for store in expected:
        if store not in loaded:
            missing.append(store)

    ignored = []
    for store, path in files.items():
        if store not in expected:
            ignored.append(path.name)

    return {
        "business_date": business_date.isoformat(),
        "expected_stores": sorted(expected),
        "loaded_stores": loaded,
        "missing_stores": sorted(missing),
        "ignored_files": sorted(ignored),
        "rows_loaded": rows_loaded,
        "rows_rejected": rows_rejected,
        "duplicates": duplicates,
        "rejects_by_reason": rejects_by_reason,
        "net_amount": f"{net_amount:.2f}",
    }
