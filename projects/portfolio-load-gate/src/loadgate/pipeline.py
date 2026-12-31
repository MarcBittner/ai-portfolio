"""land -> schema -> quality -> curate -> reconcile -> publish. Nothing is stored: the same files and
the same decisions always give the same result."""

import contextlib
import csv
import hashlib
import io
import re
import sqlite3
from datetime import date
from pathlib import Path

from .feeds import FEEDS
from .sample import MONTHS, files

SQL = Path(__file__).parent / "sql"
ROLES = ("finance", "operations", "asset")
MAX_CAPACITY_FACTOR = 0.40
TOLERANCE = 0.005


def _convert(kind, raw: str):
    if kind == "date":
        return date.fromisoformat(raw).isoformat()
    if kind == "month":
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", raw):
            raise ValueError(raw)
        return raw
    value = kind(raw)
    if kind is float and not 0 <= value < 1e12:
        raise ValueError(raw)
    if value == "":
        raise ValueError(raw)
    return value


def _issue(out: list, feed: str, line: int | None, rule: str, ref: str, detail: str, actions: list[str], severity: str = "blocking"):
    out.append({"id": f"{feed}:{line or ref}:{rule}", "feed": feed, "line": line, "rule": rule, "ref": ref,
                "detail": detail, "actions": actions, "severity": severity, "decision": None})


def land(name: str, text: str) -> dict:
    lines = text.splitlines()
    return {"name": name, "sha256": hashlib.sha256(text.encode()).hexdigest()[:16], "header": next(csv.reader([lines[0]])),
            "rows": [{"_line": n, "_raw": raw} for n, raw in enumerate(lines[1:], start=2) if raw.strip()]}


def enforce_schema(feed: dict, mapping: bool, issues: list) -> bool:
    spec = FEEDS[feed["name"]]
    header = [spec["renames"].get(h, h) if mapping else h for h in feed["header"]]
    missing = [c for c in spec["columns"] if c not in header]
    if missing:
        renamed = {o: n for o, n in spec["renames"].items() if o in feed["header"] and n in missing}
        hint = ", ".join(f"{o} looks like {n}" for o, n in renamed.items()) or "no known rename"
        _issue(issues, feed["name"], 1, "missing column", ", ".join(missing), f"The whole file is held: {hint}.",
               ["map"] if renamed else [], "blocking")
        return False
    for row in feed["rows"]:
        values = next(csv.reader(io.StringIO(row["_raw"])))
        if len(values) != len(header):
            row["_bad"] = "wrong number of fields"
            continue
        record = dict(zip(header, values, strict=True))
        row["_record"] = record
        for column, kind in spec["columns"].items():
            try:
                row[column] = _convert(kind, record[column].strip())
            except ValueError:
                row["_bad"] = f"{column} is not valid: {record[column]!r}"
    for row in feed["rows"]:
        if "_bad" in row:
            _issue(issues, feed["name"], row["_line"], "type", f"line {row['_line']}", row["_bad"], ["exclude"])
    return True


def check_quality(good: dict, issues: list, decisions: dict) -> None:
    for name, rows in good.items():
        spec, seen = FEEDS[name], {}
        for row in rows:
            key = tuple(row[k] for k in spec["key"])
            first = seen.setdefault(key, row)
            if first is row:
                continue
            ref = " ".join(key)
            if all(first[c] == row[c] for c in spec["columns"]):
                row["_duplicate"] = True
                _issue(issues, name, row["_line"], "exact duplicate", ref,
                       f"Same as line {first['_line']}; loaded once.", [], "removed")
            else:
                _issue(issues, name, row["_line"], "conflicting duplicate", ref,
                       f"Line {first['_line']} and line {row['_line']} give different values for one key. Line {first['_line']} is loaded unless you take this one.",
                       ["use this row", "keep first"])
                row["_rival"] = first

    sites = {r["site_id"]: r for r in good.get("sites", [])}
    contracts = {r["contract_id"]: r for r in good.get("contracts", [])}
    for row in good.get("contracts", []):
        if row["site_id"] not in sites:
            _issue(issues, "contracts", row["_line"], "unknown site", row["contract_id"],
                   f"{row['site_id']} is not in the site list.", ["exclude"])
    for row in good.get("meter", []):
        site = sites.get(row["site_id"])
        if site is None:
            _issue(issues, "meter", row["_line"], "unknown site", row["site_id"], "Not in the site list.", ["exclude"])
            continue
        ceiling = site["kw_dc"] * 730 * MAX_CAPACITY_FACTOR
        if row["kwh"] > ceiling:
            row["_suspect"] = f"meter:{row['_line']}:impossible output"
            _issue(issues, "meter", row["_line"], "impossible output", f"{row['site_id']} {row['month']}",
                   f"{row['kwh']:,.0f} kWh from a {site['kw_dc']:,.0f} kW site; the most it could make in a month is about {ceiling:,.0f}.",
                   ["exclude", "accept"])

    readings = {}
    for row in good.get("meter", []):
        # Compare invoices with the reading that would be loaded, not with one already known to be wrong.
        chosen = "_rival" not in row or decisions.get(f"meter:{row['_line']}:conflicting duplicate", {}).get("action") == "use this row"
        trusted = "_suspect" not in row or decisions.get(row["_suspect"], {}).get("action") == "accept"
        if chosen and trusted and not row.get("_duplicate"):
            readings[(row["site_id"], row["month"])] = row
    for row in good.get("invoices", []) if "contracts" in good else []:
        contract = contracts.get(row["contract_id"])
        ref = f"{row['invoice_id']} {row['month']}"
        if contract is None:
            _issue(issues, "invoices", row["_line"], "unknown contract", ref, f"{row['contract_id']} is not a contract.", ["exclude"])
            continue
        expected = round(row["kwh_billed"] * contract["rate_usd_kwh"], 2)
        if abs(expected - row["amount_usd"]) > TOLERANCE:
            _issue(issues, "invoices", row["_line"], "amount not rate x kWh", ref,
                   f"{row['amount_usd']:,.2f} billed; contract rate {contract['rate_usd_kwh']} x {row['kwh_billed']:,.0f} kWh = {expected:,.2f}.",
                   ["accept", "exclude"])
        reading = readings.get((contract["site_id"], row["month"]))
        if reading and abs(reading["kwh"] - row["kwh_billed"]) > 0.5:
            _issue(issues, "invoices", row["_line"], "billed differs from meter", ref,
                   f"Billed {row['kwh_billed']:,.0f} kWh, meter says {reading['kwh']:,.0f}.", ["accept", "exclude"])

    if "meter" in good and sites:
        have = {(r["site_id"], r["month"]) for r in good["meter"]}
        for site_id in sites:
            for month in MONTHS:
                if (site_id, month) not in have:
                    _issue(issues, "meter", None, "missing month", f"{site_id} {month}",
                           "No reading in the files. Loaded as empty, not as zero.", [], "warning")


def _total(rows: list, column: str | None) -> float | None:
    if column is None:
        return None
    total = 0.0
    for row in rows:
        with contextlib.suppress(ValueError):
            total += float(row.get("_record", {}).get(column, ""))
    return round(total, 2)


def reconcile(feeds: dict, loaded: dict, manifest: dict, issues: list, decisions: dict) -> list:
    out = []
    for name, feed in feeds.items():
        column = FEEDS[name]["total"]
        ids = {r["_line"] for r in loaded.get(name, [])}
        dup = [r for r in feed["rows"] if r.get("_duplicate")]
        held = [r for r in feed["rows"] if r["_line"] not in ids and not r.get("_duplicate")]
        sent = manifest[name]
        row_gap = sent["rows"] - len(feed["rows"])
        total_gap = None if column is None else round(sent["total"] - (_total(feed["rows"], column) or 0), 2)
        # A held file has no parsed values yet, so its totals cannot be compared.
        parsed = all("_record" in r or "_bad" in r for r in feed["rows"])
        entry = {"feed": name, "sent_rows": sent["rows"], "file_rows": len(feed["rows"]), "loaded_rows": len(ids),
                 "held_rows": len(held), "duplicate_rows": len(dup), "sent_total": sent["total"],
                 "loaded_total": _total(loaded.get(name, []), column), "held_total": _total(held, column),
                 "duplicate_total": _total(dup, column), "row_gap": row_gap, "total_gap": total_gap,
                 "balances": len(ids) + len(held) + len(dup) == len(feed["rows"]), "explained": None}
        if parsed and (row_gap or (total_gap or 0) != 0):
            detail = f"The sender's control sheet says {sent['rows']} rows"
            detail += "" if column is None else f" and {sent['total']:,.2f} total"
            detail += f"; the file is short by {row_gap} row(s)" + ("." if column is None else f" and {total_gap:,.2f}.")
            _issue(issues, name, None, "differs from control sheet", "control", detail, ["explain"])
            decision = decisions.get(f"{name}:control:differs from control sheet")
            entry["explained"] = decision["reason"] if decision else None
        out.append(entry)
    return out


def run(decisions: dict | None = None, mapping: bool = False, role: str = "asset", data: dict | None = None) -> dict:
    decisions, data = decisions or {}, data or files()
    issues: list = []
    feeds = {name: land(name, text) for name, text in data["files"].items()}
    good = {}
    for name, feed in feeds.items():
        if enforce_schema(feed, mapping, issues):
            good[name] = [r for r in feed["rows"] if "_bad" not in r]
    check_quality(good, issues, decisions)
    held_files = [n for n in feeds if n not in good]

    loaded = {name: [r for r in rows if not r.get("_duplicate") and "_rival" not in r] for name, rows in good.items()}
    by_id = {i["id"]: i for i in issues}
    for issue_id, decision in decisions.items():
        issue = by_id.get(issue_id)
        if issue and decision["action"] not in issue["actions"]:
            raise ValueError(f"{decision['action']!r} is not allowed for {issue_id}")
    for issue in issues:
        decision = decisions.get(issue["id"])
        if not decision or issue["line"] is None:
            continue
        issue["decision"] = decision
        name, line = issue["feed"], issue["line"]
        if decision["action"] == "exclude":
            loaded[name] = [r for r in loaded.get(name, []) if r["_line"] != line]
        elif decision["action"] == "use this row":
            row = next(r for r in good[name] if r["_line"] == line)
            loaded[name] = [row if r is row["_rival"] else r for r in loaded[name]]
    # A blocking row with no decision is held out of the curated tables.
    for issue in issues:
        if issue["severity"] == "blocking" and issue["decision"] is None and issue["line"] and issue["rule"] != "conflicting duplicate":
            name = issue["feed"]
            if name in loaded:
                loaded[name] = [r for r in loaded[name] if r["_line"] != issue["line"]]

    reconciliation = reconcile(feeds, loaded, data["manifest"], issues, decisions)
    for issue in issues:
        if issue["line"] is None and issue["id"] in decisions:
            issue["decision"] = decisions[issue["id"]]
    unknown = set(decisions) - {i["id"] for i in issues}
    if unknown:
        raise ValueError(f"no such exception: {sorted(unknown)[0]}")

    open_count = sum(1 for i in issues if i["severity"] == "blocking" and i["decision"] is None)
    balances = all(r["balances"] for r in reconciliation)
    published = open_count == 0 and not held_files and balances
    db = _curate(loaded)
    rows = [dict(r) for r in db.execute(f"SELECT * FROM mart_{role if role in ROLES else 'asset'} ORDER BY site_id, month")]
    db.close()

    def task(name, ok, note):
        return {"task": name, "state": "done" if ok else "blocked", "note": note}

    unexplained = [r["feed"] for r in reconciliation if (r["row_gap"] or r["total_gap"]) and not r["explained"]]
    tasks = [
        task("land", True, f"{len(feeds)} files, {sum(len(f['rows']) for f in feeds.values())} rows"),
        task("schema", not held_files, "held: " + ", ".join(held_files) if held_files else "all columns match"),
        task("quality", not open_count, f"{open_count} exceptions open"),
        task("curate", not held_files, f"{len(rows)} site-months"),
        task("reconcile", balances and not unexplained,
             "rows do not balance" if not balances else
             "control sheet difference not explained: " + ", ".join(unexplained) if unexplained else
             "rows balance and match the control sheet or are explained"),
        task("publish", published, "published" if published else "held back"),
    ]
    return {"published": published, "open": open_count, "tasks": tasks, "exceptions": issues,
            "reconciliation": reconciliation, "role": role, "rows": rows,
            "files": [{"feed": n, "sha256": f["sha256"], "rows": len(f["rows"])} for n, f in feeds.items()]}


def _curate(loaded: dict) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    for name, spec in FEEDS.items():
        columns = [*spec["columns"], "_line"]
        db.execute(f"CREATE TABLE {name} ({', '.join(columns)})")
        db.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(columns))})",
                       [[r[c] for c in columns] for r in loaded.get(name, [])])
    db.executescript((SQL / "curate.sql").read_text() + (SQL / "views.sql").read_text())
    return db


def trace(site_id: str, month: str, decisions: dict | None = None, mapping: bool = False) -> dict:
    result = run(decisions, mapping)
    data = files()["files"]
    lines = {name: text.splitlines() for name, text in data.items()}
    sources = []
    for name, text in lines.items():
        header = next(csv.reader([text[0]]))
        for n, raw in enumerate(text[1:], start=2):
            record = dict(zip(header, next(csv.reader([raw])), strict=False))
            sources.append((name, n, raw, record))
    contract_ids = {r["contract_id"] for f, _, _, r in sources if f == "contracts" and r["site_id"] == site_id}
    found = [
        {"file": f"{name}.csv", "line": n, "raw": raw, "header": lines[name][0],
         "checks": [f"{i['rule']}: {i['decision']['action'] if i['decision'] else i['severity'] if i['severity'] != 'blocking' else 'open, row held'}"
                    for i in result["exceptions"] if i["feed"] == name and i["line"] == n]}
        for name, n, raw, r in sources
        if (name == "sites" and r["site_id"] == site_id)
        or (name == "contracts" and r["site_id"] == site_id)
        or (name == "meter" and r["site_id"] == site_id and r["month"] == month)
        or (name == "invoices" and r["contract_id"] in contract_ids and r["month"] == month)
    ]
    return {"site_id": site_id, "month": month, "sources": found}
