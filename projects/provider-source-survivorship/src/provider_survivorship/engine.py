"""Bronze -> quality gate -> survivorship -> SCD2, recomputed from bronze on every call."""

import re
import sqlite3
from pathlib import Path

from .data import DEFAULT_RULES, FIELDS, LOADS, PROVIDERS, SOURCES, day_text, deliveries, luhn_ok

SQL_DIR = Path(__file__).parent / "sql"
BRONZE_COLUMNS = ["load_day", "source", "file_name", "row_num", "npi", "observed_day", "field", "value"]
PHONE = re.compile(r"\d{3}-\d{3}-\d{4}")


def query(name: str, as_of: int) -> str:
    return (SQL_DIR / f"{name}.sql").read_text().format(as_of=int(as_of))


def quality_gate(rows: list[dict]) -> list[dict]:
    """A file that fails any check is held back whole, so half a bad delivery never reaches the golden record."""
    files: dict[str, list[dict]] = {}
    for r in rows:
        files.setdefault(r["file_name"], []).append(r)
    report = []
    for name, cells in files.items():
        npis = {(c["row_num"], c["npi"]) for c in cells}
        bad_npi = sum(not luhn_ok(n) for _, n in npis)
        phones = [c["value"] for c in cells if c["field"] == "phone" and c["value"]]
        bad_phone = sum(not PHONE.fullmatch(p) or p.startswith("000") for p in phones)
        specialty = [c["value"] for c in cells if c["field"] == "specialty" and c["value"]]
        numeric_specialty = sum(bool(PHONE.fullmatch(v)) for v in specialty)
        failures = []
        if bad_npi:
            failures.append(f"{bad_npi} of {len(npis)} rows fail the NPI check digit")
        if bad_phone:
            failures.append(f"{bad_phone} of {len(phones)} phone numbers are not real numbers")
        if numeric_specialty:
            failures.append(f"{numeric_specialty} specialty values are phone numbers (columns shifted)")
        report.append({"file": name, "source": SOURCES[cells[0]["source"]], "load_day": cells[0]["load_day"],
                       "rows": len(npis), "status": "quarantined" if failures else "loaded", "failures": failures})
    return report


def rule_rows(rules: dict) -> list[tuple]:
    return [(field, source, priority, age) for field, ranked in rules.items()
            for priority, (source, age) in enumerate(ranked, start=1)]


def rules_with_top(overrides: dict[str, str]) -> dict:
    """Move the chosen source to the top of a field's ranking."""
    rules = dict(DEFAULT_RULES)
    for field, source in overrides.items():
        ranked = DEFAULT_RULES.get(field)
        if not ranked or source not in [s for s, _ in ranked]:
            raise ValueError(f"no rule for {source} on {field}")
        rules[field] = sorted(ranked, key=lambda x: x[0] != source)
    return rules


def _connect(bronze: list[dict], quarantine: list[str], rules: dict) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute(f"CREATE TABLE bronze ({', '.join(BRONZE_COLUMNS)})")
    db.executemany(f"INSERT INTO bronze VALUES ({', '.join('?' * len(BRONZE_COLUMNS))})",
                   [tuple(r[c] for c in BRONZE_COLUMNS) for r in bronze])
    db.execute("CREATE TABLE quarantine (file_name)")
    db.executemany("INSERT INTO quarantine VALUES (?)", [(n,) for n in quarantine])
    db.execute("CREATE TABLE rules (field, source, priority, max_age_days)")
    db.executemany("INSERT INTO rules VALUES (?, ?, ?, ?)", rule_rows(rules))
    return db


def run(as_of: int, rules: dict | None = None, gate: bool = True) -> dict:
    if as_of not in LOADS:
        raise ValueError(f"no delivery on day {as_of}")
    rules = rules or DEFAULT_RULES
    bronze = [r for r in deliveries() if r["load_day"] <= as_of]
    report = quality_gate(bronze)
    held = [f["file"] for f in report if f["status"] == "quarantined"] if gate else []
    if not gate:
        for f in report:
            f["status"] = "published despite failures" if f["failures"] else f["status"]
    db = _connect(bronze, held, rules)
    db.execute(f"CREATE TABLE candidates AS {query('candidates', as_of)}")
    candidates = [dict(r) for r in db.execute("SELECT * FROM candidates WHERE as_of = ? ORDER BY npi, field, place", (as_of,))]
    history = [dict(r) for r in db.execute(f"SELECT * FROM ({query('scd2', as_of)}) ORDER BY npi, field, valid_from")]
    db.close()
    golden: dict[str, dict] = {}
    for c in candidates:
        if c["place"] != 1:
            continue
        rivals = {x["value"] for x in candidates if x["npi"] == c["npi"] and x["field"] == c["field"]}
        golden.setdefault(c["npi"], {})[c["field"]] = {
            "value": c["value"], "source": c["source"], "disagreement": len(rivals) > 1, "stale": bool(c["stale"])}
    return {"as_of": as_of, "as_of_date": day_text(as_of), "golden": golden, "candidates": candidates,
            "history": history, "quality": report}


def why(candidate: dict, winner: dict) -> str:
    age = candidate["as_of"] - candidate["observed_day"]
    if candidate["place"] == 1:
        return "wins: every value is past its age limit, this source ranks highest" if candidate["stale"] else \
            f"wins: rank {candidate['priority']}, {age} days old (limit {candidate['max_age_days']})"
    if candidate["stale"] and not winner["stale"]:
        return f"loses: {age} days old, over the {candidate['max_age_days']} day limit"
    if candidate["priority"] > winner["priority"]:
        return f"loses: rank {candidate['priority']} is below rank {winner['priority']}"
    return "loses: older observation"


def lineage(result: dict, npi: str, field: str) -> dict:
    cands = [c for c in result["candidates"] if c["npi"] == npi and c["field"] == field]
    if not cands:
        raise KeyError(field)
    return {
        "npi": npi,
        "field": field,
        "candidates": [
            {"source": SOURCES[c["source"]], "value": c["value"], "observed": day_text(c["observed_day"]),
             "file": c["file_name"], "row": c["row_num"], "won": c["place"] == 1, "reason": why(c, cands[0])}
            for c in cands
        ],
        "history": [
            {"value": h["value"], "source": SOURCES[h["source"]], "valid_from": day_text(h["valid_from"]),
             "valid_to": day_text(h["valid_to"]) if h["valid_to"] else None, "is_current": h["valid_to"] is None}
            for h in result["history"] if h["npi"] == npi and h["field"] == field
        ],
    }


def changes(before: dict, after: dict) -> list[dict]:
    names = {p[0]: p[1] for p in PROVIDERS}
    out = []
    for npi, fields in after["golden"].items():
        for field in FIELDS:
            old, new = before["golden"].get(npi, {}).get(field), fields.get(field)
            if old and new and old["value"] != new["value"]:
                out.append({"npi": npi, "name": names.get(npi, npi), "field": field, "from": old["value"], "to": new["value"]})
    return out
