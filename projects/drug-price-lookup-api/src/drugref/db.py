import csv
import json
import os
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

HERE = Path(__file__).parent
DATA = HERE / "data"
DB_ROLES = {"member_services": "lookup_member_services", "analyst": "lookup_analyst"}


def check_row(row: dict, known: set, seen: set) -> tuple[tuple | None, str]:
    ndc = (row.get("ndc") or "").strip()
    if ndc not in known:
        return None, "NDC is not in the drug reference"
    try:
        price = Decimal(row.get("unit_price") or "")
    except InvalidOperation:
        return None, "Price is not a number"
    if not price.is_finite() or price <= 0:
        return None, "Price must be above zero"
    try:
        effective = date.fromisoformat(row.get("effective_date") or "")
    except ValueError:
        return None, "Effective date is not YYYY-MM-DD"
    if (ndc, effective) in seen:
        return None, "Second price for the same drug and effective date"
    seen.add((ndc, effective))
    return (ndc, price, effective), ""


def _csv(name: str) -> list[dict]:
    with open(DATA / name, newline="") as f:
        return list(csv.DictReader(f))


def load() -> None:
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        c.execute((HERE / "schema.sql").read_text())
        drugs = _csv("drugs.csv")
        for d in drugs:
            c.execute("INSERT INTO ref.drugs VALUES (%s,%s,%s,%s,%s,%s)", list(d.values()))
        known = {d["ndc"] for d in drugs}
        seen: dict[str, set] = {}
        for meta in json.loads((DATA / "files.json").read_text()):
            rows = _csv(meta["name"])
            good, bad = [], []
            for line, row in enumerate(rows, start=2):
                value, reason = check_row(row, known, seen.setdefault(meta["price_type"], set()))
                if value:
                    good.append(value)
                else:
                    bad.append((line, row.get("ndc"), reason))
            fid = c.execute(
                "INSERT INTO ref.price_files (name, source, price_type, received, rows_expected, rows_read, rows_loaded) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                (meta["name"], meta["source"], meta["price_type"], meta["received"], meta["rows_expected"],
                 len(rows), len(good))).fetchone()[0]
            for ndc, price, effective in good:
                c.execute("INSERT INTO ref.prices VALUES (%s,%s,%s,%s,%s)", (ndc, meta["price_type"], price, effective, fid))
            for line, ndc, reason in bad:
                c.execute("INSERT INTO ref.rejected_rows VALUES (%s,%s,%s,%s)", (fid, line, ndc, reason))


def read(role: str, query: str, params: tuple = ()) -> list[dict]:
    """Every request query runs here: read-only transaction, under the database role of the signed-in user."""
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as c:
        c.read_only = True
        c.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(DB_ROLES[role])))
        return c.execute(query, params).fetchall()
