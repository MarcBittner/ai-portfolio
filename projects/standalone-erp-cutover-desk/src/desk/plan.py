"""Trial load, tie-out, critical path, go or no-go and the first close. No model decides anything."""

from .data import (
    ACCOUNTS,
    ADMINS,
    CAD_RATE,
    CLOSE,
    DUPLICATE_OF,
    FIXES,
    LINES,
    MAPPING,
    ROLLBACK_HOUR,
    SPARE_HOURS,
    TASKS,
    WINDOW_HOURS,
)

TARGET = {**MAPPING, "1450": "1250", "2600": "2650"}
TASK_IDS = [t[0] for t in TASKS]


def _usd(line, rate: float) -> float:
    return round(line.amount * (rate if line.currency == "CAD" else 1), 2)


def expected(line) -> tuple[str, float]:
    return TARGET[line.account], _usd(line, CAD_RATE)


def loaded(line, fixes: set[str]) -> list[tuple[str, float]]:
    """What the load would post for one old line."""
    target = MAPPING.get(line.account)
    if line.account == "1450" and "map" in fixes:
        target = "1250"
    if line.account == "2600" and "parent" in fixes:
        target = "2650"
    if target is None:
        return []
    amount = _usd(line, CAD_RATE if "rate" in fixes else 1.0)
    if line.account == "2300" and "sign" not in fixes:
        amount = -amount
    copies = 2 if line.id == DUPLICATE_OF and "vendor" not in fixes else 1
    return [(target, amount)] * copies


def tie_out(fixes: set[str]) -> dict:
    old = dict.fromkeys(ACCOUNTS, 0.0)
    new = dict.fromkeys(ACCOUNTS, 0.0)
    why: dict[str, list[str]] = {a: [] for a in ACCOUNTS}
    for line in LINES:
        want = expected(line)
        got = loaded(line, fixes)
        old[want[0]] += want[1]
        for target, amount in got:
            new[target] += amount
        if got != [want]:
            for account in {want[0], *(t for t, _ in got)}:
                why[account].append(line.id)
    rows = [{"account": a, "name": n, "old": round(old[a], 2), "new": round(new[a], 2),
             "gap": round(new[a] - old[a], 2), "records": why[a]} for a, n in ACCOUNTS.items()]
    return {
        "rows": rows,
        "out": sum(1 for r in rows if r["gap"] or r["records"]),
        "imbalance": round(sum(new.values()), 2),
    }


def schedule(delays: dict[str, int]) -> dict:
    end: dict[str, int] = {}
    start: dict[str, int] = {}
    before: dict[str, str | None] = {}
    for tid, _, _, hours, waits in TASKS:
        last = max(waits, key=lambda w: end[w], default=None)
        start[tid] = end[last] if last else 0
        before[tid] = last
        end[tid] = start[tid] + hours + delays.get(tid, 0)
    path, node = [], "open"
    while node:
        path.append(node)
        node = before[node]
    rows = [{"id": t, "name": n, "owner": o, "hours": h + delays.get(t, 0), "delay": delays.get(t, 0),
             "waits": w, "start": start[t], "end": end[t], "critical": t in path,
             "from": clock(start[t]), "to": clock(end[t])} for t, n, o, h, w in TASKS]
    return {"rows": rows, "finish": end["open"], "finish_at": clock(end["open"]),
            "spare": WINDOW_HOURS - end["open"], "signed": end["tie"], "signed_at": clock(end["tie"])}


def clock(hour: int) -> str:
    """Hours after Friday 18:00 as a weekday and time."""
    total = 18 + hour
    day = ["Friday", "Saturday", "Sunday", "Monday", "Tuesday", "Wednesday"][min(total // 24, 5)]
    return f"{day} {total % 24:02d}:00"


def gates(tie: dict, run: dict, removed: bool) -> list[dict]:
    return [
        {"name": "The trial load ties out to the cent", "owner": "Controller", "ok": tie["out"] == 0,
         "seen": "Every account matches the old books" if not tie["out"] else f"{tie['out']} accounts do not match"},
        {"name": f"Tie-out signed by {clock(ROLLBACK_HOUR)}, the last hour to go back", "owner": "IT director",
         "ok": run["signed"] <= ROLLBACK_HOUR, "seen": f"Signed {run['signed_at']}"},
        {"name": f"Open to users with {SPARE_HOURS} hours spare before {clock(WINDOW_HOURS)}", "owner": "IT director",
         "ok": run["spare"] >= SPARE_HOURS, "seen": f"Opens {run['finish_at']}, {run['spare']} hours spare"},
        {"name": "Nobody from the former parent can change or pay anything", "owner": "Security", "ok": removed,
         "seen": "No former parent access left" if removed else f"{len(ADMINS)} former parent accounts still have access"},
    ]


def close(fixes: set[str], go: bool) -> list[dict]:
    rows = []
    for day, step, owner, needs in CLOSE:
        missing = [FIXES[f][0] for f in needs if f not in fixes]
        why = missing[0] if missing else "" if go else "Waits for a go decision"
        rows.append({"day": day, "step": step, "owner": owner, "ready": not why, "why": why})
    return rows


def note(tie: dict, run: dict, checks: list[dict]) -> str:
    failed = [c for c in checks if not c["ok"]]
    head = "GO" if not failed else "NO-GO"
    lines = [f"{head} for the NetSuite cutover weekend (rehearsal, invented data).",
             f"Open to users: {run['finish_at']}. Tie-out signed: {run['signed_at']}."]
    if failed:
        lines.append("Stopping it:")
        lines += [f"- {c['name']}: {c['seen']} ({c['owner']})" for c in failed]
        lines.append("Next: clear each line above and rehearse the load again.")
    else:
        lines.append(f"All {len(checks)} gates pass. Go back to the old books if the tie-out is not signed by {clock(ROLLBACK_HOUR)}.")
    return "\n".join(lines)


def state(fixes: set[str], delays: dict[str, int], removed: bool) -> dict:
    fixes = fixes & set(FIXES)
    tie = tie_out(fixes)
    run = schedule(delays)
    checks = gates(tie, run, removed)
    go = all(c["ok"] for c in checks)
    return {
        "tie": tie,
        "fixes": [{"id": k, "title": t, "why": w, "done": k in fixes} for k, (t, w) in FIXES.items()],
        "run": run,
        "gates": checks,
        "go": go,
        "admins": [{"user": u, "role": r, "from": f, "removed": removed} for u, r, f in ADMINS],
        "close": close(fixes, go),
        "note": note(tie, run, checks),
    }
