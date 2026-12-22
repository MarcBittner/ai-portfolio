"""A visitor's own export, scored in memory with keyword rules. Nothing is stored and no model is called."""
import csv
import hashlib
import io

from . import engine

MAX_BYTES, MAX_ROWS = 5_000_000, 20_000
ALIASES = {
    "type": ("case_type", "type", "category", "claim_type", "queue"),
    "decision": ("decision", "determination", "outcome", "result", "status"),
    "facts": ("facts", "intake", "description", "summary"),
    "date": ("decided_at", "decision_date", "date", "year"),
    "id": ("case_id", "id", "reference", "claim_id"),
}
YES = {"approve", "approved", "yes", "accept", "accepted", "pay", "paid", "allow", "allowed", "overturned", "grant", "granted", "1", "true"}


class BadFile(ValueError):
    pass


def parse(data: bytes) -> tuple[list[dict], list[dict], dict]:
    if len(data) > MAX_BYTES:
        raise BadFile(f"The file is over {MAX_BYTES // 1_000_000} MB.")
    try:
        text = data.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        rows = []
        for row in reader:
            rows.append(row)
            if len(rows) > MAX_ROWS:
                raise BadFile(f"The file has more than {MAX_ROWS:,} rows.")
    except (UnicodeDecodeError, csv.Error) as ex:
        raise BadFile("This is not a UTF-8 CSV file.") from ex
    if not rows:
        raise BadFile("The file has no rows.")
    lower = {(h or "").strip().lower(): h for h in reader.fieldnames or []}
    cols = {k: next((lower[a] for a in names if a in lower), None) for k, names in ALIASES.items()}
    missing = [k for k in ("type", "decision", "facts") if not cols[k]]
    if missing:
        raise BadFile("Missing columns: " + ", ".join(f"{ALIASES[k][0]} (or {', '.join(ALIASES[k][1:])})" for k in missing)
                      + ". The facts column holds what was known before the decision, not the reason given for it.")
    used = {v for v in cols.values() if v} | {lower.get("reason"), lower.get("rationale"), lower.get("notes")}
    extra = [h for h in reader.fieldnames if h not in used and 1 < len({r.get(h) for r in rows}) <= 30]
    cases = []
    for n, r in enumerate(rows):
        ctype, decision, facts = (str(r.get(cols[k]) or "").strip() for k in ("type", "decision", "facts"))
        if ctype and decision:
            cases.append({"id": str(r.get(cols["id"]) or "").strip() or f"row{n + 2}", "type": ctype[:120], "approve": decision.lower() in YES,
                          "facts": facts[:4000], "has_facts": len(facts) >= 20, "date": str(r.get(cols["date"]) or "") if cols["date"] else "",
                          "attrs": {h: str(r.get(h) or "")[:60] for h in extra}, "year": None})
    if not cases:
        raise BadFile("No row has both a case type and a decision.")
    if not any(c["approve"] for c in cases):
        raise BadFile(f"No decision reads as approve. Use one of: {', '.join(sorted(YES))}.")
    if cols["date"]:
        cases.sort(key=lambda c: (c["date"], c["id"]))
        cut = int(len(cases) * 0.75)
        train, test, split = cases[:cut], cases[cut:], "the oldest 75 % to find rules, the newest 25 % to test them (ISO dates sort correctly)"
    else:
        h = {c["id"]: int(hashlib.sha1(c["id"].encode()).hexdigest()[:8], 16) % 4 for c in cases}
        train, test, split = [c for c in cases if h[c["id"]]], [c for c in cases if not h[c["id"]]], "split 75/25 at random by id, so drift is not checked"
    return train, test, {"rows": len(rows), "used": len(cases), "split": split, "dated": bool(cols["date"]), "attributes": extra}


def analyse(data: bytes, target: float) -> dict:
    train, test, info = parse(data)
    cfg = {"target": target, "strict": 0.95, "split": {"test_years": []} if info["dated"] else {}}
    rules = engine.find_rules(train, cfg, {}, {})
    mapping = engine.build_map(train, test, rules, cfg, {})
    return {"info": info, "map": mapping}
