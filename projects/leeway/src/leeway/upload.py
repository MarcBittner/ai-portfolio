"""A visitor's own export, scored in memory with keyword rules. Nothing is stored and no model is called.

Nothing about the file is guessed silently: a decision value it does not know and a date that could be read two ways
are both refused, and `preview` lets the person say what they mean."""
import csv
import datetime
import hashlib
import io
import re
from collections import Counter

from . import engine

MAX_BYTES, MAX_ROWS, MAX_DECISIONS = 5_000_000, 20_000, 30
ALIASES = {
    "type": ("case_type", "type", "category", "claim_type", "queue", "line_of_business"),
    "decision": ("decision", "determination", "outcome", "result", "status"),
    "facts": ("facts", "intake", "description", "summary", "loss_description"),
    "date": ("decided_at", "decision_date", "date", "year", "closed_date"),
    "id": ("case_id", "id", "reference", "claim_id", "claim_number"),
}
REQUIRED = ("type", "decision", "facts")
YES = {"approve", "approved", "yes", "accept", "accepted", "pay", "paid", "allow", "allowed", "overturned", "grant", "granted", "1", "true"}
NO = {"deny", "denied", "no", "reject", "rejected", "refuse", "refused", "decline", "declined", "upheld", "disallow", "disallowed", "not approved", "0", "false"}
NUMERIC = re.compile(r"^(\d{1,2})([/.-])(\d{1,2})\2(\d{4})(?:[ T].*)?$")
ISO = re.compile(r"^(\d{4})([/.-])(\d{1,2})\2(\d{1,2})(?:[ T].*)?$")
NAMED = ("%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y")


class BadFile(ValueError):
    pass


def read(data: bytes) -> tuple[list[str], list[dict]]:
    if len(data) > MAX_BYTES:
        raise BadFile(f"The file is over {MAX_BYTES // 1_000_000} MB.")
    try:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        rows = []
        for row in reader:
            rows.append(row)
            if len(rows) > MAX_ROWS:
                raise BadFile(f"The file has more than {MAX_ROWS:,} rows.")
    except (UnicodeDecodeError, csv.Error) as ex:
        raise BadFile("This is not a UTF-8 CSV file.") from ex
    if not rows:
        raise BadFile("The file has no rows.")
    return [h for h in reader.fieldnames or [] if h], rows


def guess_columns(headers: list[str]) -> dict[str, str]:
    lower = {re.sub(r"\s+", "_", h.strip().lower()): h for h in headers}
    return {k: next((lower[a] for a in names if a in lower), "") for k, names in ALIASES.items()}


def columns_for(headers: list[str], choices: dict) -> dict[str, str]:
    cols = guess_columns(headers)
    for k, v in (choices.get("columns") or {}).items():
        if k in cols:
            if v and v not in headers:
                raise BadFile(f"The file has no column called {str(v)[:60]!r}.")
            cols[k] = v or ""
    picked = [cols[k] for k in REQUIRED if cols[k]]
    if len(set(picked)) < len(picked):
        raise BadFile("Case kind, decision and facts must be three different columns.")
    return cols


def cell(row: dict, column: str) -> str:
    return str(row.get(column) or "").strip() if column else ""


def decision_values(rows: list[dict], column: str) -> list[dict]:
    seen: Counter = Counter()
    shown = {}
    for r in rows:
        v = cell(r, column)
        if v:
            seen[v.lower()] += 1
            shown.setdefault(v.lower(), v)
    return [{"value": shown[k], "key": k, "count": n, "suggest": "approve" if k in YES else "deny" if k in NO else ""} for k, n in seen.most_common()]


def date_reading(values: list[str]) -> dict:
    """How the numeric dates of a column read: month first, day first, not needed, or not settled by the file."""
    pairs = [(int(m.group(1)), int(m.group(3))) for m in (NUMERIC.match(v) for v in values) if m]
    day_first = next((v for v in values if (m := NUMERIC.match(v)) and int(m.group(1)) > 12), None)
    month_first = next((v for v in values if (m := NUMERIC.match(v)) and int(m.group(3)) > 12), None)
    if day_first and month_first:
        return {"order": None, "ask": False, "problem": f"The dates mix day-first and month-first: {day_first} and {month_first}."}
    if day_first:
        return {"order": "dmy", "ask": False, "problem": None}
    if month_first:
        return {"order": "mdy", "ask": False, "problem": None}
    unsure = next((v for v, (a, b) in zip((v for v in values if NUMERIC.match(v)), pairs, strict=True) if a != b), None)
    if unsure:
        return {"order": None, "ask": True, "problem": f"A date such as {unsure} can be read two ways, and nothing in the file settles it. Say whether the day or the month comes first."}
    return {"order": "mdy", "ask": False, "problem": None}


def parse_date(value: str, order: str) -> datetime.date | None:
    try:
        if m := ISO.match(value):
            return datetime.date(int(m.group(1)), int(m.group(3)), int(m.group(4)))
        if m := NUMERIC.match(value):
            a, b = int(m.group(1)), int(m.group(3))
            day, month = (a, b) if order == "dmy" else (b, a)
            return datetime.date(int(m.group(4)), month, day)
    except ValueError:
        return None
    for fmt in NAMED:
        try:
            return datetime.datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


def read_dates(values: list[str], order: str | None) -> list[datetime.date]:
    empty = [n for n, v in enumerate(values) if not v]
    if empty:
        raise BadFile(f"{len(empty)} rows have no date (first: line {empty[0] + 2}). Fill them in, or choose no date column.")
    if all(re.fullmatch(r"(19|20)\d\d", v) for v in values):
        return [datetime.date(int(v), 1, 1) for v in values]
    reading = date_reading(values)
    if reading["ask"]:
        if order not in ("mdy", "dmy"):
            raise BadFile(reading["problem"])
    elif reading["problem"]:
        raise BadFile(reading["problem"])
    else:
        order = reading["order"]
    out = []
    for n, v in enumerate(values):
        d = parse_date(v, order)
        if d is None:
            raise BadFile(f"The date on line {n + 2} cannot be read: {v[:40]!r}. Use 2025-03-31, or choose no date column.")
        out.append(d)
    return out


def preview(data: bytes, choices: dict | None = None) -> dict:
    """What the file seems to say, for a person to confirm before anything is scored."""
    headers, rows = read(data)
    cols = columns_for(headers, choices or {})
    out = {"rows": len(rows), "headers": headers, "columns": cols, "decisions": [], "date": None,
           "sample": {h: cell(rows[0], h)[:80] for h in headers}}
    if cols["decision"]:
        values = decision_values(rows, cols["decision"])
        out["too_many_values"] = len(values) if len(values) > MAX_DECISIONS else 0
        out["decisions"] = values[:MAX_DECISIONS]
    if cols["date"]:
        dates = [v for r in rows if (v := cell(r, cols["date"]))]
        reading = date_reading(dates)
        bad = next((v for v in dates if parse_date(v, reading["order"] or "mdy") is None and not re.fullmatch(r"(19|20)\d\d", v)), None)
        if bad and not reading["problem"]:
            reading["problem"] = f"Some dates cannot be read, for example {bad[:40]!r}."
        out["date"] = {**reading, "examples": dates[:3], "empty": len(rows) - len(dates)}
    return out


def parse(data: bytes, choices: dict | None = None) -> tuple[list[dict], list[dict], dict]:
    choices = choices or {}
    headers, rows = read(data)
    cols = columns_for(headers, choices)
    missing = [k for k in REQUIRED if not cols[k]]
    if missing:
        raise BadFile("Missing columns: " + ", ".join(f"{ALIASES[k][0]} (or {', '.join(ALIASES[k][1:])})" for k in missing)
                      + ". The facts column holds what was known before the decision, not the reason given for it.")
    values = decision_values(rows, cols["decision"])
    if len(values) > MAX_DECISIONS:
        raise BadFile(f"The decision column has {len(values):,} different values. Pick the column that holds the decision.")
    said = {str(k).strip().lower(): v for k, v in (choices.get("decisions") or {}).items()}
    meaning = {v["key"]: said.get(v["key"]) or v["suggest"] for v in values}
    unknown = [v for v in values if meaning[v["key"]] not in ("approve", "deny", "skip")]
    if unknown:
        listed = ", ".join(f"{v['value'][:40]!r} ({v['count']} rows)" for v in unknown[:8])
        raise BadFile(f"These decision values are not ones it knows: {listed}. Say for each whether it means approve, not approve, or leave out.")
    kept, left_out, incomplete = [], 0, 0
    for n, r in enumerate(rows):
        ctype, decision = cell(r, cols["type"]), cell(r, cols["decision"]).lower()
        if not ctype or not decision:
            incomplete += 1
        elif meaning[decision] == "skip":
            left_out += 1
        else:
            kept.append((n, r, ctype, meaning[decision] == "approve"))
    if not kept:
        raise BadFile("No row has both a case type and a decision.")
    if not any(k[3] for k in kept):
        raise BadFile(f"No decision reads as approve. Use one of: {', '.join(sorted(YES))}, or say which value means approve.")
    dates = None
    if cols["date"]:
        all_dates = read_dates([cell(r, cols["date"]) for r in rows], choices.get("date_order"))
        dates = [all_dates[n] for n, *_ in kept]
    used = {v for v in cols.values() if v} | {h for h in headers if h.strip().lower() in ("reason", "rationale", "notes")}
    extra = [h for h in headers if h not in used and 1 < len({r.get(h) for r in rows}) <= 30]
    cases = []
    for i, (n, r, ctype, approve) in enumerate(kept):
        facts = cell(r, cols["facts"])
        cases.append({"id": cell(r, cols["id"]) or f"row{n + 2}", "type": ctype[:120], "approve": approve, "facts": facts[:4000],
                      "has_facts": len(facts) >= 20, "date": dates[i].isoformat() if dates else "",
                      "attrs": {h: str(r.get(h) or "")[:60] for h in extra}, "year": None})
    if dates:
        cases.sort(key=lambda c: (c["date"], c["id"]))
        cut = int(len(cases) * 0.75)
        train, test = cases[:cut], cases[cut:]
        split = "the oldest 75 % to find rules and the newest 25 % to test them"
        if train and test:
            split += f" (rules from {train[0]['date']} to {train[-1]['date']}, tests from {test[0]['date']} to {test[-1]['date']})"
    else:
        h = {c["id"]: int(hashlib.sha1(c["id"].encode()).hexdigest()[:8], 16) % 4 for c in cases}
        train, test, split = [c for c in cases if h[c["id"]]], [c for c in cases if not h[c["id"]]], "split 75/25 at random by id, so drift is not checked"
    return train, test, {"rows": len(rows), "used": len(cases), "left_out": left_out, "incomplete": incomplete, "split": split,
                         "dated": bool(dates), "attributes": extra,
                         "approve_values": [v["value"] for v in values if meaning[v["key"]] == "approve"],
                         "deny_values": [v["value"] for v in values if meaning[v["key"]] == "deny"]}


def analyse(data: bytes, target: float, choices: dict | None = None) -> dict:
    train, test, info = parse(data, choices)
    cfg = {"target": target, "strict": 0.95, "split": {"test_years": []} if info["dated"] else {}}
    rules = engine.find_rules(train, cfg, {}, {})
    mapping = engine.build_map(train, test, rules, cfg, {})
    return {"info": info, "map": mapping}
