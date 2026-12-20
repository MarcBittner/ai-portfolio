import csv
import io
import re
from collections import defaultdict
from datetime import date, datetime


def _date(value: str, formats: list[str]) -> date | None:
    value = (value or "").strip()
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def _name(row: dict, cfg: dict) -> tuple[str, str]:
    if cfg["mode"] == "split":
        return row[cfg["last"]].strip().title(), row[cfg["first"]].strip().title()
    raw = row[cfg["column"]].strip()
    if "," in raw:
        last, first = (p.strip() for p in raw.split(",", 1))
    else:
        parts = raw.split()
        last, first = parts[-1], " ".join(parts[:-1])
    first = re.sub(r"\b[A-Za-z]\b\.?", "", first).strip()
    return last.title(), first.title()


def normalize(csv_text: str, cfg: dict, source: str) -> tuple[list[dict], list[dict]]:
    records, findings = [], []
    reader = csv.DictReader(io.StringIO(csv_text.strip()), delimiter=cfg["delimiter"])
    missing = [c for c in (cfg["id"], cfg["dob"]["column"], cfg["start"]["column"], cfg["status"]["column"]) if c not in (reader.fieldnames or [])]
    if missing:
        return [], [{"row": 0, "id": "", "severity": "blocker", "issue": f"config names columns not in the file: {', '.join(missing)}"}]
    for n, row in enumerate(reader, start=1):
        rid = row[cfg["id"]].strip()
        last, first = _name(row, cfg["name"])
        dob = _date(row[cfg["dob"]["column"]], cfg["dob"]["formats"])
        start = _date(row[cfg["start"]["column"]], cfg["start"]["formats"])
        raw_status = row[cfg["status"]["column"]].strip()
        status = cfg["status"]["map"].get(raw_status)
        sm = cfg["sentence_months"]
        try:
            months = round(float(row[sm["column"]]) * sm["multiplier"])
        except ValueError:
            months = None
        for ok, sev, msg in (
            (dob is not None, "error", f"unparseable birth date {row[cfg['dob']['column']]!r}"),
            (start is not None, "warn", "missing or unparseable start date"),
            (status is not None, "error", f"unmapped status code {raw_status!r}: agency must rule"),
            (months is not None, "warn", "missing sentence length"),
        ):
            if not ok:
                findings.append({"row": n, "id": rid, "severity": sev, "issue": msg})
        records.append({
            "source": source, "source_id": rid, "last": last, "first": first,
            "dob": dob.isoformat() if dob else None, "start": start.isoformat() if start else None,
            "status": status, "location": (row.get(cfg["location"]) or "").strip().title() or None, "sentence_months": months,
        })
    return records, findings


def _key(r: dict) -> tuple[str, str, str] | None:
    return (r["last"].lower(), r["first"].lower().split(" ")[0], r["dob"]) if r["dob"] else None


def dedupe(records: list[dict]) -> tuple[list[dict], list[dict]]:
    groups: dict = defaultdict(list)
    singles = []
    for r in records:
        k = _key(r)
        (groups[k] if k else singles).append(r)
    people, duplicates = [], []
    for members in groups.values():
        people.append({**members[0], "source_ids": [f"{m['source']}:{m['source_id']}" for m in members]})
        if len(members) > 1:
            dates_differ = len({m["start"] for m in members}) > 1
            duplicates.append({
                "person": f"{members[0]['first']} {members[0]['last']}", "dob": members[0]["dob"],
                "records": [f"{m['source']}:{m['source_id']}" for m in members],
                "conflict": "start dates disagree" if dates_differ else "identical on every field",
            })
    people += [{**s, "source_ids": [f"{s['source']}:{s['source_id']}"]} for s in singles]
    return people, duplicates


def months_remaining(person: dict, today: date) -> int | None:
    if not (person["start"] and person["sentence_months"] is not None) or person["status"] != "INCARCERATED":
        return None
    s = date.fromisoformat(person["start"])
    return person["sentence_months"] - ((today.year - s.year) * 12 + today.month - s.month)


def run(files: dict[str, str], configs: dict[str, dict], today: date | None = None) -> dict:
    today = today or date(2026, 12, 1)
    records, findings = [], []
    for source, text in files.items():
        r, f = normalize(text, configs[source], source)
        records += r
        findings += [{**x, "source": source} for x in f]
    people, duplicates = dedupe(records)
    near = []
    for p in people:
        left = months_remaining(p, today)
        if left is not None and left <= 12:
            near.append({"person": f"{p['first']} {p['last']}", "months_left": max(left, 0), "ids": p["source_ids"]})
    by_status: dict = defaultdict(int)
    for p in people:
        by_status[p["status"] or "UNMAPPED"] += 1
    return {
        "as_of": today.isoformat(),
        "rows_in": len(records), "people_out": len(people),
        "people": people, "duplicates": duplicates, "findings": findings,
        "by_status": dict(by_status), "nearing_release_12m": near,
        "assumption": "Release estimate = start date + sentence months, ignoring credits and good time; the agency must supply those rules.",
    }
