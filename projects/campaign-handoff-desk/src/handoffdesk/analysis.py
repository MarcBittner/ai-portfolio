"""Every number on screen is computed here from the export rows."""

import csv
import io
from datetime import date
from statistics import mean

from .data import CHECKS, HEADER

MAX_ROWS = 5000


class BadExport(ValueError):
    pass


def to_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, HEADER, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def parse_csv(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()))
    missing = [h for h in HEADER if h not in (reader.fieldnames or [])]
    if missing:
        raise BadExport("Missing columns: " + ", ".join(missing))
    rows = []
    for line, row in enumerate(reader, start=2):
        try:
            ready, started, finished = (date.fromisoformat(row[k]) for k in ("ready", "started", "finished"))
            row["hours"] = float(row["hours"])
        except (TypeError, ValueError):
            raise BadExport(f"Line {line}: dates must be YYYY-MM-DD and hours a number") from None
        if not (ready <= started <= finished) or not 0 <= row["hours"] <= 10000:
            raise BadExport(f"Line {line}: need ready <= started <= finished and hours from 0 to 10000")
        if not (row["stage"] or "").strip():
            raise BadExport(f"Line {line}: stage is empty")
        rows.append(row)
        if len(rows) > MAX_ROWS:
            raise BadExport(f"More than {MAX_ROWS} rows")
    if not rows:
        raise BadExport("No task rows")
    return rows


def stages(rows: list[dict]) -> list[dict]:
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row["stage"], []).append(row)
    out = []
    for name, items in grouped.items():
        waits = [(date.fromisoformat(r["started"]) - date.fromisoformat(r["ready"])).days for r in items]
        works = [(date.fromisoformat(r["finished"]) - date.fromisoformat(r["started"])).days for r in items]
        back = sum(1 for r in items if r["sent_back_for"])
        out.append({
            "stage": name,
            "team": items[0]["team"],
            "tasks": len(items),
            "wait_days": round(mean(waits), 1),
            "work_days": round(mean(works), 1),
            "total_days": round(mean(waits) + mean(works), 1),
            "sent_back_pct": round(100 * back / len(items)),
            "hand_hours": round(sum(float(r["hours"]) for r in items if r["by_hand"].lower() == "yes")),
        })
    return out


def findings(rows: list[dict]) -> dict:
    table = stages(rows)
    slowest = max(table, key=lambda s: s["total_days"])
    hand = max(table, key=lambda s: s["hand_hours"])
    reasons: dict[str, int] = {}
    for row in rows:
        if row["sent_back_for"]:
            reasons[row["sent_back_for"]] = reasons.get(row["sent_back_for"], 0) + 1
    return {
        "stages": table,
        "slowest": slowest,
        "most_hand_work": hand if hand["hand_hours"] else None,
        "reasons": sorted(reasons.items(), key=lambda kv: (-kv[1], kv[0])),
        "tasks": len(rows),
    }


def preflight_effect(rows: list[dict], stage: str = "MLR review") -> dict:
    """Counts past send-backs the checklist covers. Extra days are compared with tasks that passed first time."""
    items = [r for r in rows if r["stage"] == stage]
    catchable = {reason for _, reason in CHECKS.values()}

    def days(r):
        return (date.fromisoformat(r["finished"]) - date.fromisoformat(r["started"])).days

    clean = [days(r) for r in items if not r["sent_back_for"]]
    back = [r for r in items if r["sent_back_for"]]
    caught = [r for r in back if r["sent_back_for"] in catchable]
    base = mean(clean) if clean else 0
    saved = sum(max(0, days(r) - base) for r in caught)
    before = mean(days(r) for r in items) if items else 0
    return {
        "stage": stage,
        "sent_back": len(back),
        "caught": len(caught),
        "days_saved": round(saved),
        "days_before": round(before, 1),
        "days_after": round(before - saved / len(items), 1) if items else 0,
    }


def workload(people: list[tuple], tasks: list[tuple]) -> dict:
    """Moves whole tasks from overloaded people to someone with the skill and the spare hours."""
    skills = {name: set(s) for name, s, _ in people}
    capacity = {name: hours for name, _, hours in people}
    load = dict.fromkeys(capacity, 0)
    for *_, hours, owner in tasks:
        load[owner] += hours
    after = dict(load)
    moves = []
    for title, campaign, stage, hours, owner in sorted(tasks, key=lambda t: -t[3]):
        if after[owner] <= capacity[owner]:
            continue
        fits = [n for n in capacity if n != owner and stage in skills[n] and capacity[n] - after[n] >= hours]
        if not fits:
            continue
        to = max(fits, key=lambda n: capacity[n] - after[n])
        after[owner] -= hours
        after[to] += hours
        moves.append({"task": title, "campaign": campaign, "hours": hours, "from": owner, "to": to})
    table = [{"person": n, "capacity": capacity[n], "planned": load[n], "after": after[n],
              "skills": sorted(skills[n])} for n in capacity]
    escalate = [{"person": p["person"], "hours_over": p["after"] - p["capacity"]} for p in table
                if p["after"] > p["capacity"]]
    return {"people": table, "moves": moves, "escalate": escalate}


def sop(effect: dict) -> str:
    steps = "\n".join(f"{i}. Confirm: {label}." for i, (label, _) in enumerate(CHECKS.values(), start=1))
    return f"""# SOP: Pre-flight before {effect['stage']}

Owner: process engineer. Used by: project managers and media teams.
When: a piece is ready to go to {effect['stage']}.

## Steps
{steps}
{len(CHECKS) + 1}. Run pre-flight. If an item fails, its author fixes it. Do not send.
{len(CHECKS) + 2}. When every item passes, send to review.

## Why
{effect['caught']} of {effect['sent_back']} past send-backs were for one of these items.

## Check that it keeps working
- Monthly: share of pieces approved first time.
- Monthly: working days in {effect['stage']} (baseline {effect['days_before']}, expected {effect['days_after']}).
- Add an item when the same new send-back reason appears twice.
"""
