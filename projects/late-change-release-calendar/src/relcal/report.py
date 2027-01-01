"""One planning run, turned into everything the page and the Excel file show."""

from datetime import timedelta
from time import perf_counter

from relcal.dates import short, span, workday_before
from relcal.manual import settle
from relcal.messages import message, no_message
from relcal.planner import RULES, as_planned, collisions, plan, score
from relcal.readiness import FAILS, checks, state_of
from relcal.reasons import WORDS, for_manager

ONE = timedelta(days=1)


def _count(n, many="releases"):
    return f"{WORDS[n]} {many}"


def _bar(placed):
    return {"start": placed.start and placed.start.isoformat(), "end": placed.end and placed.end.isoformat(),
            "go": placed.go.isoformat()}


def overview(cal, weeks):
    """The calendar as it stands with the change this late, before anything is planned again."""
    late = cal.late(weeks)
    placed = as_planned(late)
    return {
        "today": cal.today.isoformat(), "today_text": short(cal.today), "weeks": weeks,
        "shared_change": cal.shared_change, "holidays": sorted(d.isoformat() for d in cal.holidays),
        "collisions": [{"kind": c.kind, "releases": [c.first, c.second], "text": c.text} for c in collisions(late)],
        "releases": [{"key": r.key, "name": r.name, "team": r.team, "client": r.client, "old": r.old_date.isoformat(),
                      "old_text": short(r.old_date),
                      "bar": {**_bar(placed[r.key]), "go": (r.went_live or r.old_date).isoformat()}}
                     for r in cal.releases],
    }


def _headline(cal, rows):
    moved = sum(r["moved"] for r in rows)
    stay = len(rows) - moved
    if moved:
        first = f"{_count(moved, 'release' if moved == 1 else 'releases')} move{'s' if moved == 1 else ''}, " \
                f"{WORDS[stay]} stay{'s' if stay == 1 else ''}"
    else:
        first = f"Nothing moves; all {WORDS[len(rows)]} keep their dates"
    missed = sorted((r for r in rows if r["missed_days"]), key=lambda r: r["missed_days"])
    no_go = [r for r in rows if r["state"] == "no-go"]
    parts = [first[0].upper() + first[1:]]
    if not missed:
        parts.append("no contract date is missed")
    if no_go:
        why = next(c for c in no_go[0]["checks"] if c["state"] == FAILS)
        reason = ("it has no way back that fits its night" if why["label"].startswith("A way back")
                  else f"this fails: {why['label'].lower()}")
        who = "one may not go live yet, because " + reason if len(no_go) == 1 else \
            f"{WORDS[len(no_go)]} may not go live yet"
        parts.append(who)
    text = "; ".join(parts) + "."
    if missed:
        names = " and ".join(f"{r['name']}'s by {r['missed_days']} days" for r in missed)
        text += (f" No calendar keeps every contract date. The closest one misses {names}. "
                 "That is a decision for a person to take with the client.")
    return text


def _if_not_fixed(cal, late, result, release):
    """Push the no-go release past its night and see who has to follow."""
    after = plan(late, floors={release.key: result.placements[release.key].go + ONE})
    if after.problem:
        return after.problem
    own = after.placements[release.key].go
    text = f"If it is not settled, {release.name} goes to {short(own)}"
    others = []
    for other in cal.releases:
        now, then = result.placements[other.key].go, after.placements[other.key].go
        if other.key != release.key and now != then:
            late_note = ", after its contract date" if then > other.contract else ""
            others.append(f"{other.name} moves too, to {short(then)}{late_note}")
    return text + ("; " + "; ".join(others) if others else "; nothing else moves") + "."


def report(cal, weeks):
    late = cal.late(weeks)
    started = perf_counter()
    result = plan(late)
    planning_ms = (perf_counter() - started) * 1000
    data = {**overview(cal, weeks), "rules": list(RULES), "orders": result.orders,
            "planning_ms": round(planning_ms, 1), "rows": []}
    if result.problem:
        data["headline"] = result.problem
        return data
    for release in late.releases:
        placed = result.placements[release.key]
        items = [] if release.went_live else checks(late, release, placed, result.placements)
        state = state_of(release, items)
        moved = placed.go != release.old_date
        decide_by = workday_before(placed.go, late.holidays) if state == "no-go" else None
        row = {
            "key": release.key, "name": release.name, "team": release.team, "client": release.client,
            "old": release.old_date.isoformat(), "old_text": short(release.old_date),
            "new": placed.go.isoformat(), "new_text": short(placed.go), "moved": moved,
            "contract_text": short(release.contract), "missed_days": max(0, (placed.go - release.contract).days),
            "test_text": span(placed.start, placed.end) if placed.start else "",
            "reason": for_manager(late, release, result.placements, weeks), "state": state, "checks": items,
            "decide_by": short(decide_by) if decide_by else "",
            "decide_by_date": decide_by.isoformat() if decide_by else "",
            "owner": release.backout_owner, "if_not": "", "bar": _bar(placed),
            "message": message(late, release, result.placements, weeks, state, decide_by) if moved else None,
            "no_message": "" if moved else no_message(release, result.placements, state, decide_by),
        }
        if state == "no-go":
            row["if_not"] = _if_not_fixed(cal, late, result, release)
        data["rows"].append(row)
    data["headline"] = _headline(cal, data["rows"])
    hand = settle(late)
    over, moved, _ = score(late, hand)
    mine_over, mine_moved, _ = score(late, result.placements)
    same = all(hand[k].go == result.placements[k].go for k in hand)
    data["by_hand"] = {
        "same": same,
        "text": ("Settling the collisions one by one, nearer contract date first, gives the same dates here."
                 if same else
                 f"Settling the collisions one by one, nearer contract date first, moves {WORDS[moved]} and misses "
                 f"{over} contract days here. This calendar moves {WORDS[mine_moved]} and misses {mine_over}."),
    }
    return data
