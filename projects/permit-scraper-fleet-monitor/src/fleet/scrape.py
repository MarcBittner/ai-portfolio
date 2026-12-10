"""Run a scraper spec against a page, and the contract every scraper has to pass."""

from __future__ import annotations

import re
import statistics
from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup

from . import portals

FIELDS = list(portals.LABELS)


def baseline_spec(county: str) -> dict:
    layout = portals.COUNTIES[county][2]
    row = "tr.permit" if layout == "table" else ".permit"
    suffix = "" if layout == "table" else " b"
    fields = {k: {"sel": f".c-{k}{suffix}", "fmt": "text"} for k in FIELDS}
    fields["issued"]["fmt"] = "date_mdy"
    fields["valuation"]["fmt"] = "money"
    return {"row": row, "fields": fields, "fetch": {"delay_s": 1}}


def parse_value(text: str, fmt: str):
    if fmt == "money":
        m = re.fullmatch(r"\$([\d,]+)", text)
        return int(m.group(1).replace(",", "")) if m else None
    if fmt.startswith("date_"):
        pattern = {"date_mdy": "%m/%d/%Y", "date_dmy": "%d/%m/%Y"}[fmt]
        try:
            return datetime.strptime(text, pattern).date().isoformat()
        except ValueError:
            return None
    return text or None


def extract(html: str, spec: dict) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for node in soup.select(spec["row"]):
        rec = {}
        for name, f in spec["fields"].items():
            cell = node.select_one(f["sel"])
            rec[name] = parse_value(cell.get_text(strip=True), f["fmt"]) if cell else None
        rows.append(rec)
    return rows


def run(county: str, spec: dict, change: str) -> tuple[portals.Response, list[dict]]:
    res = portals.fetch(county, spec["fetch"]["delay_s"], change)
    return res, extract(res.body, spec) if res.status == 200 else []


def contract(county: str, status: int, rows: list[dict]) -> list[dict]:
    """The checks, each with the evidence a reviewer needs. History is yesterday's accepted run."""
    history = {r["permit_no"]: r for r in portals.records(county, portals.TODAY - timedelta(days=1))}
    n = len(rows)
    checks = []

    def add(key: str, title: str, ok: bool, evidence: str):
        checks.append({"id": key, "title": title, "ok": ok, "evidence": evidence})

    add("fetch", "Page fetched", status == 200, f"HTTP {status}")
    add("rows", "Row count near history", n >= len(history) // 2, f"{n} rows, yesterday {len(history)}")
    missing = sum(1 for r in rows for k in FIELDS if r.get(k) is None)
    add("fields", "Every required field readable", n > 0 and missing == 0, f"{missing} empty or unparseable")
    code = portals.COUNTIES[county][1]
    bad_no = sum(1 for r in rows if not re.fullmatch(rf"{code}-\d\d-\d+", r.get("permit_no") or ""))
    add("permit_no", "Permit numbers match the county format", n > 0 and bad_no == 0, f"{bad_no} do not match")
    bad_type = sum(1 for r in rows if r.get("type") not in portals.TYPES)
    add("type", "Permit types are known", n > 0 and bad_type == 0, f"{bad_type} unknown")
    lo, hi = portals.TODAY - timedelta(days=45), portals.TODAY
    outside = sum(1 for r in rows if not r.get("issued") or not lo <= date.fromisoformat(r["issued"]) <= hi)
    add("window", "Issue dates inside the listing window", n > 0 and outside == 0,
        f"{outside} outside {lo.isoformat()} to {hi.isoformat()}")
    values = [r["valuation"] for r in rows if isinstance(r.get("valuation"), int)]
    usual = statistics.median(r["valuation"] for r in history.values())
    got = statistics.median(values) if values else 0
    add("median", "Median valuation within 3x of history", bool(values) and usual / 3 <= got <= usual * 3,
        f"median ${got:,.0f}, yesterday ${usual:,.0f}")
    both = [r for r in rows if r.get("permit_no") in history]
    differ = [(r, history[r["permit_no"]], k) for r in both for k in ("issued", "valuation")
              if r.get(k) != history[r["permit_no"]][k]]
    ev = f"{len(both)} permits seen yesterday, {len(differ)} values changed"
    if differ:
        r, old, k = differ[0]
        ev += f" (e.g. {r['permit_no']} {k}: was {old[k]}, now {r.get(k)})"
    add("anchor", "Permits seen yesterday still read the same", bool(both) and not differ, ev)
    return checks


def passed(checks: list[dict]) -> bool:
    return all(c["ok"] for c in checks)
