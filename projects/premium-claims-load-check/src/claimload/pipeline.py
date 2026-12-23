import os
import re
import sqlite3
from pathlib import Path

from . import data

SQL = Path(__file__).parent / "sql"
MODEL = Path(os.environ.get("MODEL_PATH", Path(__file__).parents[2] / "model" / "premium_claims.tmdl"))

# Which report column each model measure is computed into.
MEASURE_COLUMNS = {
    "Written premium": "written",
    "Earned premium": "earned",
    "Paid losses": "paid",
    "Incurred losses": "incurred",
    "Claim count": "claims",
    "Loss ratio": "loss_ratio",
}
EDITABLE = {"premium": ["expiry_date", "written_premium"], "claim": ["policy_number", "loss_date", "paid_amount"]}


DUPLICATE = "Same policy sent twice"


def measures() -> dict[str, str]:
    return dict(re.findall(r"measure '([^']+)' = (.+)", MODEL.read_text()))


def build(months: list[str], corrections: dict[str, dict]) -> sqlite3.Connection:
    """Rebuild everything from the files, so loading a month again cannot double count."""
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    script = (SQL / "bronze_silver.sql").read_text()
    split = script.index("-- Money")
    db.executescript(script[:split])
    for month in months:
        for kind, table in (("premium", "bronze_premium"), ("claims", "bronze_claim")):
            f = data.files(month)[kind]
            for n, row in enumerate(f["rows"], start=2):
                line_id = f"{month}/{kind}/{n}"
                fixed = {**row, **corrections.get(line_id, {})}
                cols = ["line_id", "month", *f["fields"]]
                db.execute(
                    f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    [line_id, month, *(fixed[c] for c in f["fields"])],
                )
    db.executescript(script[split:])
    gold = (SQL / "gold.sql").read_text()
    split = gold.index("CREATE TABLE fact_premium")
    db.executescript(gold[:split])
    db.executemany("INSERT INTO dim_program VALUES (?, ?)", data.PROGRAMS.items())
    db.executemany(
        "INSERT INTO dim_month VALUES (?, ?, ?)",
        [(m, f"{m}-01", data.month_end(m).isoformat()) for m in months],
    )
    db.executescript(gold[split:])
    return db


def reconciliation(db: sqlite3.Connection, months: list[str]) -> list[dict]:
    out = []
    for month in months:
        for kind, typed, silver, held, amount in (
            ("premium", "typed_premium", "silver_premium", "held_premium", "written_cents"),
            ("claims", "typed_claim", "silver_claim", "held_claim", "paid_cents"),
        ):
            def total(sql: str, month: str = month) -> tuple[int, float]:
                n, cents = db.execute(sql, [month]).fetchone()
                return n, (cents or 0) / 100

            loaded = total(f"SELECT COUNT(*), SUM({amount}) FROM {silver} WHERE month = ?")
            kept_out = total(
                f"SELECT COUNT(*), SUM(t.{amount}) FROM {typed} t JOIN {held} h USING (line_id) WHERE t.month = ?"
            )
            sent = data.files(month)[kind]
            out.append(
                {
                    "month": month,
                    "file": kind,
                    "rows_sent": len(sent["rows"]),
                    "rows_loaded": loaded[0],
                    "rows_held": kept_out[0],
                    "file_total": sent["control_total"],
                    "loaded_total": loaded[1],
                    "held_total": kept_out[1],
                    "difference": round(sent["control_total"] - loaded[1] - kept_out[1], 2) + 0.0,
                }
            )
    return out


def _suggestion(db: sqlite3.Connection, kind: str, row: dict, reason: str) -> dict:
    """A proposed fix for a person to check. Nothing is applied on its own."""
    if kind == "claim" and reason.startswith("No accepted policy"):
        parts = row["policy_number"].split("-")
        if len(parts) == 3:
            hit = db.execute(
                "SELECT policy_number FROM silver_premium WHERE program_code = ? AND policy_number LIKE ?",
                [parts[0], f"%-{parts[2]}"],
            ).fetchall()
            hit = [h[0] for h in hit if sorted(h[0]) == sorted(row["policy_number"])]
            if len(hit) == 1:
                return {"policy_number": hit[0]}
    return {}


def held_rows(db: sqlite3.Connection) -> list[dict]:
    out = []
    for kind in ("premium", "claim"):
        sql = f"SELECT b.*, h.reason FROM bronze_{kind} b JOIN held_{kind} h USING (line_id) ORDER BY b.line_id"
        for r in db.execute(sql):
            row = dict(r)
            reason = row.pop("reason")
            out.append(
                {
                    "line_id": row["line_id"],
                    "kind": kind,
                    "key": row["claim_number"] if kind == "claim" else row["policy_number"],
                    "reason": reason,
                    "values": {} if reason == DUPLICATE else {c: row[c] for c in EDITABLE[kind]},
                    "suggested": _suggestion(db, kind, row, reason),
                }
            )
    return out


def report(db: sqlite3.Connection) -> dict:
    rows = [dict(r) for r in db.execute((SQL / "report.sql").read_text())]
    total = {k: sum(r[k] for r in rows) for k in ("written", "earned", "paid", "incurred", "claims")}
    total["loss_ratio"] = total["incurred"] / total["earned"] if total["earned"] else None
    total["program"] = "All programs"
    return {"rows": rows, "total": total}
