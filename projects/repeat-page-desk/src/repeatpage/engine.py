from pathlib import Path

from .data import PAGES, SETTINGS

FIXES = Path(__file__).parent / "fixes"
FOLD_MINUTES = 240
BY_ID = {p["id"]: p for p in PAGES}
SETTING_IDS = {s["id"] for s in SETTINGS}


def _minutes(event):
    h, m = event["time"].split(":")
    return event["day"] * 1440 + int(h) * 60 + int(m)


def replay_one(page, fixed):
    """What the on-call person would have seen if the fix had been on for the whole period."""
    rows, open_since = [], {}
    for event in sorted(page["events"], key=_minutes):
        now = _minutes(event)
        note = ""
        if not fixed:
            outcome = "paged"
        elif event["fact"] == page["fix_when"]:
            outcome = "fixed"
        else:
            first = open_since.get(event["host"])
            if first is not None and now - first < FOLD_MINUTES:
                outcome = "folded"
                note = "Added to the page already open for this host."
            else:
                outcome = "paged"
                note = page["refusal"]
                open_since[event["host"]] = now
        rows.append({**event, "fact_text": page["facts"][event["fact"]], "outcome": outcome, "note": note})
    return rows


def replay(fixes):
    unknown = set(fixes) - BY_ID.keys()
    if unknown:
        raise KeyError(", ".join(sorted(unknown)))
    items = []
    for page in PAGES:
        rows = replay_one(page, page["id"] in fixes)
        items.append({
            "id": page["id"],
            "title": page["title"],
            "where": page["where"],
            "events": len(rows),
            "pages": sum(r["outcome"] == "paged" for r in rows),
            "fixed": sum(r["outcome"] == "fixed" for r in rows),
            "folded": sum(r["outcome"] == "folded" for r in rows),
            "rows": rows,
        })
    items.sort(key=lambda i: -i["events"])
    totals = {k: sum(i[k] for i in items) for k in ("events", "pages", "fixed", "folded")}
    return {"items": items, "totals": totals}


def detail(page_id):
    page = BY_ID[page_id]
    return {k: page[k] for k in ("id", "title", "checks", "fix_name", "fix_file", "refusal")} | {
        "fix_text": (FIXES / page["fix_file"]).read_text()
    }


def plan(ids, keep_break_glass):
    unknown = set(ids) - SETTING_IDS
    if unknown:
        raise KeyError(", ".join(sorted(unknown)))
    changes, blocked = [], []
    for s in SETTINGS:
        if s["id"] not in ids:
            continue
        if s.get("locks_out") and not keep_break_glass:
            blocked.append({"id": s["id"], "system": s["system"], "reason": s["locks_out"]})
        else:
            changes.append({"id": s["id"], "system": s["system"], "setting": s["setting"], "change": s["change"]})
    return {"changes": changes, "blocked": blocked}
