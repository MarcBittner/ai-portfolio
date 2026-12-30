"""Forecast a priority-ordered plan: one queue per owner, dependencies first, capacity is five days less production load."""

import csv
import io
import math

DEFAULT_LOAD = 1.0
EPS = 1e-9
ROLES = {"Rowan": "Principal, packet path", "Imani": "Staff, routing", "Theo": "Staff, telemetry", "Sasha": "Architect, virtual switching", "Devon": "Staff, test and release"}
SAMPLE_LOAD = {"Rowan": 1.5, "Imani": 1.0, "Theo": 1.0, "Sasha": 1.0, "Devon": 1.0}
_SAMPLE = [
    ("NET-1", "Reproduce the failover stall from packet captures", "Faster failover", "Imani", 4, 1, "", "production"),
    ("NET-2", "Bring link failover under 200 ms", "Faster failover", "Imani", 9, 3, "NET-1", "roadmap"),
    ("NET-3", "Take the packet classifier off its global lock", "Throughput", "Rowan", 10, 3, "", "roadmap"),
    ("NET-4", "Fix the crash in the TAP interface reader", "Field quality", "Rowan", 3, 1, "", "production"),
    ("NET-5", "Stream interface counters over gNMI", "Telemetry", "Theo", 8, 3, "", "roadmap"),
    ("NET-6", "OpenConfig model for link policy", "Telemetry", "", 5, 3, "", "roadmap"),
    ("NET-7", "Alert on failover time from the new counters", "Telemetry", "Theo", 3, 4, "NET-5 NET-2", "roadmap"),
    ("NET-8", "Move the test rig to Open vSwitch", "Release quality", "Sasha", 7, 3, "", "debt"),
    ("NET-9", "Throughput test in CI with a pass limit", "Release quality", "Devon", 6, 3, "NET-8", "roadmap"),
    ("NET-10", "Release candidate with a rollback drill", "Release quality", "Devon", 5, 4, "NET-2 NET-9", "roadmap"),
    ("NET-11", "IPv6 routing on the low-bandwidth profile", "Faster failover", "Imani", 6, 6, "", "roadmap"),
    ("NET-12", "Remove the old configuration parser", "Release quality", "Sasha", 6, 5, "", "debt"),
]
HEADER = ["id", "title", "owner", "days", "due_week", "depends", "kind"]


def sample():
    return [{"id": i, "title": t, "objective": o, "owner": w, "days": d, "due": due, "depends": dep.split(), "kind": k} for i, t, o, w, d, due, dep, k in _SAMPLE]


def from_csv(text):
    lines = [r for r in csv.reader(io.StringIO(text.strip())) if any(c.strip() for c in r)]
    if not lines or [c.strip().lower() for c in lines[0]] != HEADER:
        raise ValueError("header: the first line must be " + ",".join(HEADER))
    if len(lines) == 1:
        raise ValueError("csv: no items under the header")
    if len(lines) > 61:
        raise ValueError("csv: at most 60 items")
    out = []
    for n, row in enumerate(lines[1:], 2):
        if len(row) != len(HEADER):
            raise ValueError(f"line {n}: {len(HEADER)} fields expected, {len(row)} found")
        r = dict(zip(HEADER, (c.strip() for c in row), strict=True))
        try:
            days = float(r["days"])
        except ValueError:
            raise ValueError(f"line {n}: days must be a number, not '{r['days']}'") from None
        if not 0 < days <= 200:
            raise ValueError(f"line {n}: days must be above 0 and at most 200")
        if not r["due_week"].isdigit() or not 1 <= int(r["due_week"]) <= 26:
            raise ValueError(f"line {n}: due_week must be a week from 1 to 26")
        kind = r["kind"] or "roadmap"
        if kind not in ("roadmap", "debt", "production"):
            raise ValueError(f"line {n}: kind must be roadmap, debt or production")
        if not r["id"] or len(r["id"]) > 20:
            raise ValueError(f"line {n}: id must be 1 to 20 characters")
        out.append({"id": r["id"], "title": r["title"][:120], "owner": r["owner"][:40], "days": days, "due": int(r["due_week"]), "depends": r["depends"].split()[:10], "kind": kind})
    return out


def _check(items):
    by = {}
    for i in items:
        if i["id"] in by:
            raise ValueError(f"id: {i['id']} is used twice")
        by[i["id"]] = i
    for i in items:
        for d in i["depends"]:
            if d not in by:
                raise ValueError(f"depends: {i['id']} waits for {d}, which is not in the plan")
    done = set()

    def walk(i, path):
        if i in path:
            raise ValueError("depends: items wait for each other in a circle: " + ", ".join(path[path.index(i) :]))
        if i not in done:
            for d in by[i]["depends"]:
                walk(d, path + [i])
            done.add(i)

    for i in by:
        walk(i, [])
    return by


def _schedule(by, load, deferred):
    free, last, rows = {}, {}, {}

    def place(key):
        if key in rows:
            return rows[key]
        i = by[key]
        deps = [place(d) for d in i["depends"]]
        row = dict(i, start=None, finish=None, finish_week=None)
        stuck = [d["id"] for d in deps if d["finish"] is None]
        if key in deferred:
            row.update(status="deferred", why="taken out of this plan")
        elif not i["owner"]:
            row.update(status="no owner", why="nobody is accountable for it, so it has no date")
        elif stuck:
            row.update(status="blocked", why="waits for " + ", ".join(stuck) + ", which has no date")
        else:
            who = i["owner"]
            cap = 5 - min(4.0, max(0.0, load.get(who, DEFAULT_LOAD)))
            mine = free.get(who, 0.0)
            after = max(deps, key=lambda d: d["finish"], default=None)
            start = max(mine, after["finish"] if after else 0.0)
            finish = start + i["days"] / cap
            if after and after["finish"] > mine + EPS:
                why = f"waits for {after['id']}, done in week {after['finish_week']}"
            elif mine > EPS:
                why = f"queued behind {last[who]} with {who}"
            else:
                why = f"{who} can start now"
            status = "late" if finish > i["due"] + EPS else "tight" if finish > i["due"] - 0.2 + EPS else "on time"
            row.update(start=round(start, 2), finish=finish, finish_week=math.ceil(finish - EPS), status=status, why=f"{why}; {cap:g} days a week for planned work")
            free[who], last[who] = finish, key
        rows[key] = row
        return row

    for key in by:
        place(key)
    return [rows[k] for k in by]


def _chain(by, key):
    seen = [key]
    for k in seen:
        seen += [d for d in by[k]["depends"] if d not in seen]
    return seen


def _tradeoffs(by, rows, load, deferred):
    def after(key, ld, out):
        return next(r for r in _schedule(by, ld, out) if r["id"] == key)

    found = []
    for late in (r for r in rows if r["status"] == "late"):
        key, chain = late["id"], _chain(by, late["id"])
        for c in reversed(rows):
            if c["id"] in chain or c["finish"] is None or c["kind"] == "production":
                continue
            new = after(key, load, deferred | {c["id"]})
            if new["status"] in ("on time", "tight"):
                found.append({"late": key, "defer": c["id"], "text": f"Defer {c['id']} ({c['title']}) and {key} lands in week {new['finish_week']}, due week {late['due']}."})
                break
        covers = []
        for who in dict.fromkeys(by[k]["owner"] for k in chain):
            now = load.get(who, DEFAULT_LOAD)
            for step in range(1, int(now * 2) + 1):
                new = after(key, load | {who: now - step / 2}, deferred)
                if new["status"] in ("on time", "tight"):
                    covers.append((step / 2, who, new["finish_week"]))
                    break
        if covers:
            days, who, week = min(covers)
            text = f"Have someone else take {days:g} day{'' if days == 1 else 's'} a week of {who}'s production work and {key} lands in week {week}, due week {late['due']}."
            found.append({"late": key, "cover": who, "days": days, "text": text})
    return found


def _note(rows, tradeoffs, week):
    live = [r for r in rows if r["status"] != "deferred"]
    good = [r for r in live if r["status"] in ("on time", "tight")]
    share = len(good) / len(live) if live else 1
    level = "High" if share >= 0.85 else "Medium" if share >= 0.6 else "Low"
    out = [f"Delivery status: {len(good)} of {len(live)} commitments are forecast on time. Confidence: {level}."]
    late = [f"- {r['id']} {r['title']}: forecast week {r['finish_week']}, due week {r['due']} ({r['why'].split(';')[0]})." for r in live if r["status"] == "late"]
    out += ["", "Will miss:", *late] if late else ["", "No commitment is forecast late."]
    nodate = [f"- {r['id']} {r['title']}: {r['why']}." for r in live if r["status"] in ("no owner", "blocked")]
    if nodate:
        out += ["", "No date:", *nodate]
    tight = [r["id"] for r in live if r["status"] == "tight"]
    if tight:
        out += ["", "Less than a day of slack: " + ", ".join(tight) + "."]
    ask = [f"- {t['text']}" for t in tradeoffs[:3]] + [f"- Name an owner for {r['id']}." for r in live if r["status"] == "no owner"]
    if ask:
        out += ["", "Decision needed:", *ask]
    if week:
        out += ["", "This week: " + ", ".join(f"{w['id']} ({w['owner']}, {'finishes' if w['finishes'] else 'in progress'})" for w in week) + "."]
    dropped = [r["id"] for r in rows if r["status"] == "deferred"]
    if dropped:
        out += ["", "Deferred: " + ", ".join(dropped) + "."]
    return "\n".join(out)


def forecast(items, load=None, deferred=()):
    load, deferred = dict(load or {}), set(deferred)
    by = _check(items)
    rows = _schedule(by, load, deferred)
    week = [{"id": r["id"], "title": r["title"], "owner": r["owner"], "finishes": r["finish"] <= 1 + EPS} for r in rows if r["start"] is not None and r["start"] < 1 - EPS]
    tradeoffs = _tradeoffs(by, rows, load, deferred)
    people = [
        {"name": w, "role": ROLES.get(w, ""), "load": min(4.0, max(0.0, load.get(w, DEFAULT_LOAD))), "days": sum(r["days"] for r in rows if r["owner"] == w and r["finish"] is not None)}
        for w in dict.fromkeys(i["owner"] for i in items if i["owner"])
    ]
    planned = [r for r in rows if r["status"] != "deferred"]
    stats = {
        "total": len(planned),
        "on_time": sum(r["status"] in ("on time", "tight") for r in planned),
        "late": sum(r["status"] == "late" for r in planned),
        "no_date": sum(r["status"] in ("no owner", "blocked") for r in planned),
        "unplanned_pct": round(100 * sum(p["load"] for p in people) / (5 * len(people))) if people else 0,
        "upkeep_pct": round(100 * sum(r["days"] for r in planned if r["kind"] != "roadmap") / sum(r["days"] for r in planned)) if planned else 0,
    }
    return {"items": rows, "week": week, "tradeoffs": tradeoffs, "people": people, "stats": stats, "note": _note(rows, tradeoffs, week)}
