"""Schedules interfaces into weeks. Two separate limits: engineers to build, and seats at the bank's security review."""
import csv
import io

from .data import FIELDS, MT, STYLES

FOCUS_DAYS = 3.5  # build days one engineer gets out of a week
PAIR = 2  # most engineers on one interface
MAX_ROWS = 500
HORIZON = 520


class BadInput(ValueError):
    pass


def read_csv(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text.strip()))
    missing = [f for f in ("id", "source", "target", "style", "message", "effort_days") if f not in (reader.fieldnames or [])]
    if missing:
        raise BadInput(f"Line 1: missing column {', '.join(missing)}.")
    rows, seen = [], set()
    for line, raw in enumerate(reader, start=2):
        if len(rows) >= MAX_ROWS:
            raise BadInput(f"At most {MAX_ROWS} interfaces.")
        v = {k: (x or "").strip() for k, x in raw.items() if k in FIELDS}
        for f in ("id", "source", "target"):
            if not v[f]:
                raise BadInput(f"Line {line}, {f}: empty.")
        if v["id"] in seen:
            raise BadInput(f"Line {line}, id: {v['id']} is used twice.")
        seen.add(v["id"])
        if v["style"] not in STYLES:
            raise BadInput(f"Line {line}, style: use one of {', '.join(STYLES)}.")
        try:
            effort, hops = int(v["effort_days"]), int(v.get("hops") or 1)
        except ValueError:
            raise BadInput(f"Line {line}, effort_days and hops: whole numbers.") from None
        if not 1 <= effort <= 200:
            raise BadInput(f"Line {line}, effort_days: between 1 and 200.")
        flag = lambda name, default: (v.get(name) or default).lower() in ("yes", "true", "1")  # noqa: E731, B023
        rows.append({
            "id": v["id"], "source": v["source"], "target": v["target"], "style": v["style"], "message": v["message"], "platform": v.get("platform") or "not stated",
            "effort_days": effort, "depends_on": [d for d in v.get("depends_on", "").replace(";", " ").split() if d], "money": flag("money", "no"),
            "idempotent": flag("idempotent", "yes"), "hops": hops, "owner": flag("owner", "yes"), "contract": flag("contract", "yes"), "needs_full_data": flag("needs_full_data", "no"),
        })
    if not rows:
        raise BadInput("No interfaces in the file.")
    for r in rows:
        unknown = [d for d in r["depends_on"] if d not in seen]
        if unknown:
            raise BadInput(f"{r['id']}, depends_on: {unknown[0]} is not in the file.")
    return rows


def to_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, FIELDS, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({**r, "depends_on": " ".join(r["depends_on"]), **{k: "yes" if r[k] else "no" for k in ("money", "idempotent", "owner", "contract", "needs_full_data")}})
    return out.getvalue()


def order(rows: list[dict]) -> list[str]:
    """Ids with every prerequisite before the interfaces that need it."""
    needs = {r["id"]: set(r["depends_on"]) for r in rows}
    done: list[str] = []
    placed: set[str] = set()
    while needs:
        ready = sorted(i for i, d in needs.items() if d <= placed)
        if not ready:
            raise BadInput(f"depends_on goes in a circle: {', '.join(sorted(needs)[:6])}.")
        done += ready
        placed.update(ready)
        for i in ready:
            del needs[i]
    return done


def schedule(rows: list[dict], *, engineers: int, weeks: int, freeze: int, seats: int, review_weeks: int, edge: bool = False, defer: bool = False) -> dict:
    by_id = {r["id"]: r for r in rows}
    ids = order(rows)
    mandatory = {i for i in ids if by_id[i]["message"] in MT}
    needed = set(mandatory)
    for i in reversed(ids):
        if i in needed:
            needed.update(by_id[i]["depends_on"])
    translated = {i for i in mandatory if edge and not by_id[i]["needs_full_data"]}
    effort = {i: max(1, round(by_id[i]["effort_days"] * 0.4)) if i in translated else by_id[i]["effort_days"] for i in ids}
    todo = [i for i in ids if i in needed or not defer]

    tail = {i: 0.0 for i in ids}  # longest chain of work hanging on each interface
    for i in reversed(ids):
        for d in by_id[i]["depends_on"]:
            tail[d] = max(tail[d], tail[i] + effort[i])
    todo.sort(key=lambda i: (i not in needed, -tail[i], -effort[i], i))

    rank = {i: n for n, i in enumerate(todo)}

    left = {i: float(effort[i]) for i in todo}
    start, built, in_review, live = {}, {}, {}, {}
    queue: list[str] = []
    waiting_review = 0
    for week in range(1, HORIZON + 1):
        for i, since in list(in_review.items()):
            if week >= since + review_weeks:
                live[i] = week - 1
                del in_review[i]
        queue.sort(key=rank.__getitem__)  # work the date needs goes through review first
        while queue and len(in_review) < seats:
            # work the date does not need holds at most one seat while needed work is still coming
            if queue[0] not in needed and any(i not in needed for i in in_review) and any(i in needed and i not in live and i not in in_review for i in todo):
                break
            in_review[queue.pop(0)] = week
        waiting_review += len(queue)
        hours = engineers * FOCUS_DAYS
        for i in todo:
            if hours <= 0:
                break
            if i in built or any(d not in live for d in by_id[i]["depends_on"]):
                continue
            step = min(left[i], PAIR * FOCUS_DAYS, hours)
            start.setdefault(i, week)
            left[i] -= step
            hours -= step
            if left[i] <= 1e-9:
                built[i] = week
                queue.append(i)
        if len(live) == len(todo):
            break

    last = weeks - freeze
    items = [{"id": i, "mandatory": i in mandatory, "needed": i in needed, "translated": i in translated, "effort": effort[i],
              "start": start.get(i), "built": built.get(i), "live": live.get(i), "late": i in mandatory and live.get(i, HORIZON + 1) > last} for i in todo]
    late = [x for x in items if x["late"]]
    return {
        "items": items, "last_release_week": last, "mandatory": len(mandatory), "in_time": len(mandatory) - len(late), "translated": len(translated),
        "effort_days": sum(effort[i] for i in todo), "finish_week": max(live.values(), default=0), "review_queue_weeks": waiting_review,
    }


def levers(rows: list[dict], settings: dict, base: dict) -> list[dict]:
    """The same plan with one thing changed, so the binding limit shows."""
    trials = [("2 more engineers", {"engineers": settings["engineers"] + 2}), ("2 more review seats", {"seats": settings["seats"] + 2})]
    if not settings["edge"]:
        trials.append(("translate at the edge where no data is lost", {"edge": True}))
    if not settings["defer"]:
        trials.append(("defer work the date does not need", {"defer": True}))
    out = [{"label": label, "change": change, "gain": schedule(rows, **{**settings, **change})["in_time"] - base["in_time"]} for label, change in trials]
    return sorted(out, key=lambda x: -x["gain"])
