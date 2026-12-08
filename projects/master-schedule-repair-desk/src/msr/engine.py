"""Hard-constraint checker, student placement and repair search. No model code here."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

from msr.data import COURSES, MAX_LOAD, PERIODS, ROOMS, STUDENTS, TEACHERS

SCENARIOS = {
    "brooks_pt": "Mr Brooks goes part-time: not available periods 5 and 6",
    "lab2_closed": "Lab 2 is closed for a ventilation repair",
    "chen_leave": "Ms Chen is on leave for the term",
    "green_leave": "Ms Green is on leave for the term",
    "gym_closed": "The gym is closed (roof)",
}
ORDER = list(SCENARIOS)


@dataclass(frozen=True)
class Sec:
    id: str
    course: str
    teacher: str
    room: str
    period: int


def base_schedule() -> tuple[Sec, ...]:
    from msr.schedule import BASE
    return tuple(Sec(*row) for row in BASE)


@dataclass(frozen=True)
class World:
    unavailable: tuple[tuple[str, tuple[int, ...]], ...]
    closed: frozenset[str]
    leave: frozenset[str]

    def teacher_unavailable(self, t: str) -> tuple[int, ...]:
        return dict(self.unavailable).get(t, ())


def world(scenarios) -> World:
    sc = set(scenarios)
    un = {t: tuple(v["unavailable"]) for t, v in TEACHERS.items() if v["unavailable"]}
    if "brooks_pt" in sc:
        un["T2"] = (5, 6)
    closed = {r for s, r in (("lab2_closed", "LAB2"), ("gym_closed", "GYM")) if s in sc}
    leave = {t for s, t in (("chen_leave", "T3"), ("green_leave", "T7")) if s in sc}
    return World(tuple(sorted(un.items())), frozenset(closed), frozenset(leave))


def violations(sched: tuple[Sec, ...], w: World) -> list[dict]:
    out: list[dict] = []
    by_tp: dict = defaultdict(list)
    by_rp: dict = defaultdict(list)
    load: dict = defaultdict(list)
    for s in sched:
        cname = COURSES[s.course][0]
        if s.teacher in w.leave:
            out.append({"kind": "unstaffed", "sec": s.id, "text": f"{cname} {s.id}: {TEACHERS[s.teacher]['name']} is on leave"})
        elif s.course not in TEACHERS[s.teacher]["certs"]:
            out.append({"kind": "uncertified", "sec": s.id, "text": f"{cname} {s.id}: {TEACHERS[s.teacher]['name']} is not certified"})
        elif s.period in w.teacher_unavailable(s.teacher):
            out.append({"kind": "unavailable", "sec": s.id, "text": f"{cname} {s.id}: {TEACHERS[s.teacher]['name']} is not available in period {s.period}"})
        if s.room in w.closed:
            out.append({"kind": "room_closed", "sec": s.id, "text": f"{cname} {s.id}: {s.room} is closed"})
        elif ROOMS[s.room][0] != COURSES[s.course][2]:
            out.append({"kind": "room_type", "sec": s.id, "text": f"{cname} {s.id} needs a {COURSES[s.course][2]} room, not {s.room}"})
        by_tp[(s.teacher, s.period)].append(s)
        by_rp[(s.room, s.period)].append(s)
        load[s.teacher].append(s)
    for (t, p), ss in sorted(by_tp.items()):
        for s in ss[1:]:
            out.append({"kind": "teacher_double", "sec": s.id, "text": f"{TEACHERS[t]['name']} is in {ss[0].id} and {s.id} in period {p}"})
    for (r, p), ss in sorted(by_rp.items()):
        for s in ss[1:]:
            out.append({"kind": "room_double", "sec": s.id, "text": f"{r} holds {ss[0].id} and {s.id} in period {p}"})
    for t, ss in sorted(load.items()):
        if len(ss) > MAX_LOAD:
            out.append({"kind": "load", "sec": ss[-1].id, "text": f"{TEACHERS[t]['name']} teaches {len(ss)} sections (max {MAX_LOAD})"})
    return sorted(out, key=lambda v: (v["sec"], v["kind"]))


def _runs(s: Sec, w: World) -> bool:
    return (s.teacher not in w.leave and s.course in TEACHERS[s.teacher]["certs"]
            and s.period not in w.teacher_unavailable(s.teacher)
            and s.room not in w.closed and ROOMS[s.room][0] == COURSES[s.course][2])


def place_students(sched: tuple[Sec, ...], w: World) -> dict:
    """First-come placement: each student gets distinct periods, seats limited by room size."""
    secs: dict[str, list[Sec]] = defaultdict(list)
    for s in sched:
        if _runs(s, w):
            secs[s.course].append(s)
    seats = {s.id: ROOMS[s.room][1] for s in sched}
    got = 0
    short: dict[str, int] = defaultdict(int)
    for _sid, req in STUDENTS:
        best = _best_fit(req, secs, seats)
        for sec_id in best.values():
            if sec_id:
                seats[sec_id] -= 1
        for c, sec_id in best.items():
            if sec_id:
                got += 1
            else:
                short[c] += 1
    total = sum(len(r) for _, r in STUDENTS)
    return {"met": got, "total": total, "unmet": total - got, "short": dict(sorted(short.items()))}


def _best_fit(req, secs, seats) -> dict:
    order = sorted(req, key=lambda c: len(secs.get(c, ())))
    best: dict = {}
    best_n = -1

    def go(i: int, used: frozenset, cur: dict, n: int) -> bool:
        nonlocal best, best_n
        if i == len(order):
            if n > best_n:
                best, best_n = dict(cur), n
            return n == len(order)
        c = order[i]
        for s in secs.get(c, ()):
            if s.period not in used and seats[s.id] > 0:
                cur[c] = s.id
                if go(i + 1, used | {s.period}, cur, n + 1):
                    return True
        cur[c] = None
        if n + (len(order) - i - 1) > best_n:
            return go(i + 1, used, cur, n)
        return False

    go(0, frozenset(), {}, 0)
    return best


def apply_move(sched: tuple[Sec, ...], m: dict) -> tuple[Sec, ...]:
    return tuple(Sec(s.id, s.course, m["teacher"], m["room"], m["period"]) if s.id == m["sec"] else s for s in sched)


@lru_cache(maxsize=4096)
def _step(sched: tuple[Sec, ...], w: World) -> tuple[str | None, int, tuple[dict, ...]]:
    """All legal single-section moves for the first violating section, ordered by unmet requests after the move."""
    vs = violations(sched, w)
    if not vs:
        return None, 0, ()
    target = vs[0]["sec"]
    cur = next(s for s in sched if s.id == target)
    n0 = len(vs)
    cands = []
    for p in PERIODS:
        for r, (rt, _) in ROOMS.items():
            if rt != COURSES[cur.course][2] or r in w.closed:
                continue
            for t, tv in TEACHERS.items():
                if cur.course not in tv["certs"] or t in w.leave:
                    continue
                if (p, r, t) == (cur.period, cur.room, cur.teacher):
                    continue
                m = {"sec": target, "period": p, "room": r, "teacher": t}
                nxt = apply_move(sched, m)
                nv = violations(nxt, w)
                if any(v["sec"] == target for v in nv) or len(nv) >= n0:
                    continue
                changes = (p != cur.period) + (r != cur.room) + (t != cur.teacher)
                cands.append({**m, "unmet": place_students(nxt, w)["unmet"], "changes": changes, "open_after": len(nv)})
    cands.sort(key=lambda c: (c["unmet"], c["open_after"], c["changes"], c["period"], c["room"], c["teacher"]))
    return target, n0, tuple(cands)


@lru_cache(maxsize=4096)
def _finish(sched: tuple[Sec, ...], w: World) -> tuple[int, int]:
    """Unmet requests and open violations after repairing greedily to the end."""
    for _ in range(40):
        _, _, cs = _step(sched, w)
        if not cs:
            break
        sched = apply_move(sched, cs[0])
    return place_students(sched, w)["unmet"], len(violations(sched, w))


def options(sched: tuple[Sec, ...], w: World, top: int = 5, look: int = 6) -> dict:
    """Legal moves for the first violating section. The best few one-step moves are re-ranked by where a greedy finish ends."""
    target, n0, cands = _step(sched, w)
    if target is None:
        return {"target": None, "options": [], "open": 0, "candidates": 0}
    cur = next(s for s in sched if s.id == target)
    ranked = []
    for c in cands[:look]:
        fu, fo = _finish(apply_move(sched, c), w)
        ranked.append({**c, "final_unmet": fu, "final_open": fo})
    ranked.sort(key=lambda c: (c["final_open"], c["final_unmet"], c["unmet"], c["changes"], c["period"], c["room"], c["teacher"]))
    rest = [{**c, "final_unmet": None, "final_open": None} for c in cands[look:]]
    out = (ranked + rest)[:top]
    for i, c in enumerate(out):
        c["label"] = chr(65 + i % 26)
        c["text"] = describe(c, cur)
    return {"target": target, "options": out, "open": n0, "candidates": len(cands)}


def describe(c: dict, cur: Sec) -> str:
    bits = []
    if c["period"] != cur.period:
        bits.append(f"period {cur.period} to {c['period']}")
    if c["room"] != cur.room:
        bits.append(f"{cur.room} to {c['room']}")
    if c["teacher"] != cur.teacher:
        bits.append(f"{TEACHERS[cur.teacher]['name']} to {TEACHERS[c['teacher']]['name']}")
    return f"{cur.id} {COURSES[cur.course][0]}: " + ", ".join(bits)


def summary(sched: tuple[Sec, ...], w: World) -> dict:
    pl = place_students(sched, w)
    vs = violations(sched, w)
    return {"violations": vs, "unmet": pl["unmet"], "met": pl["met"], "total": pl["total"], "short": pl["short"],
            "pct": round(100 * pl["met"] / pl["total"], 1)}


@lru_cache(maxsize=1)
def _base() -> tuple[Sec, ...]:
    return base_schedule()


def replay(scenarios, moves: list[dict]) -> tuple[tuple[Sec, ...], World]:
    """Rebuild a schedule from scenarios plus applied moves; every move must be one of the legal top options."""
    w = world(scenarios)
    sched = _base()
    for m in moves:
        opts = options(sched, w, top=500)["options"]
        key = (m.get("sec"), m.get("period"), m.get("room"), m.get("teacher"))
        if not any((o["sec"], o["period"], o["room"], o["teacher"]) == key for o in opts):
            raise ValueError(f"move {key} is not a legal repair at this point")
        sched = apply_move(sched, {"sec": key[0], "period": key[1], "room": key[2], "teacher": key[3]})
    return sched, w


def grid(sched: tuple[Sec, ...]) -> list[dict]:
    return [{"id": s.id, "course": s.course, "name": COURSES[s.course][0], "teacher": s.teacher,
             "teacher_name": TEACHERS[s.teacher]["name"], "room": s.room, "period": s.period} for s in sched]


def auto_repair(scenarios, pick) -> dict:
    """Repair until nothing legal is left. pick(options) returns the option to apply."""
    w = world(scenarios)
    sched = _base()
    steps = []
    for _ in range(40):
        o = options(sched, w)
        if not o["options"]:
            break
        c = pick(o["options"])
        sched = apply_move(sched, c)
        steps.append(c["text"])
    s = summary(sched, w)
    return {"steps": steps, "open": len(s["violations"]), "unmet": s["unmet"], "pct": s["pct"]}


def best_pick(opts):
    return opts[0]


def naive_pick(opts):
    return min(opts, key=lambda c: (c["period"], c["room"], c["teacher"]))


CASES = [
    ("Mr Brooks part-time", ["brooks_pt"], "repairable"),
    ("Lab 2 closed", ["lab2_closed"], "repairable"),
    ("Brooks part-time and Lab 2 closed", ["brooks_pt", "lab2_closed"], "repairable"),
    ("Ms Chen on leave", ["chen_leave"], "partly"),
    ("Ms Green on leave", ["green_leave"], "abstain"),
    ("Gym closed", ["gym_closed"], "abstain"),
]


@lru_cache(maxsize=1)
def evalset() -> dict:
    w0 = summary(_base(), world([]))
    rows = []
    for name, sc, cls in CASES:
        before = summary(_base(), world(sc))
        ranked = auto_repair(sc, best_pick)
        naive = auto_repair(sc, naive_pick)
        rows.append({"case": name, "class": cls, "open_before": len(before["violations"]), "unmet_before": before["unmet"],
                     "ranked_open": ranked["open"], "ranked_unmet": ranked["unmet"], "ranked_pct": ranked["pct"],
                     "naive_open": naive["open"], "naive_unmet": naive["unmet"], "naive_pct": naive["pct"],
                     "abstains_right": cls != "abstain" or ranked["steps"] == []})
    ok = (w0["unmet"] == 0 and not w0["violations"] and all(r["abstains_right"] for r in rows)
          and all(r["ranked_unmet"] <= r["naive_unmet"] and r["ranked_open"] <= r["naive_open"] for r in rows))
    per_class: dict = defaultdict(lambda: {"cases": 0, "ranked_unmet": 0, "naive_unmet": 0})
    for r in rows:
        pc = per_class[r["class"]]
        pc["cases"] += 1
        pc["ranked_unmet"] += r["ranked_unmet"]
        pc["naive_unmet"] += r["naive_unmet"]
    return {"base": {"unmet": w0["unmet"], "pct": w0["pct"]}, "rows": rows, "per_class": dict(per_class), "gate_ok": ok,
            "mean_pct_ranked": round(math.fsum(r["ranked_pct"] for r in rows) / len(rows), 1),
            "mean_pct_naive": round(math.fsum(r["naive_pct"] for r in rows) / len(rows), 1)}


def selftest() -> list[dict]:
    base = _base()
    w = world([])
    rows = []

    def t(name: str, ok: bool):
        rows.append({"case": name, "ok": bool(ok)})

    t("base schedule has no hard violations", not violations(base, w))
    t("base schedule seats every request", place_students(base, w)["unmet"] == 0)
    s = base[0]
    dbl = tuple(Sec(x.id, x.course, s.teacher, x.room, s.period) if x.id == base[1].id else x for x in base)
    t("a teacher in two rooms in one period is caught", any(v["kind"] == "teacher_double" for v in violations(dbl, w)))
    lab = next(x for x in base if COURSES[x.course][2] == "lab")
    wr = tuple(Sec(x.id, x.course, x.teacher, "R101", x.period) if x.id == lab.id else x for x in base)
    t("a lab course in a plain classroom is caught", any(v["kind"] == "room_type" for v in violations(wr, w)))
    t("a closed room is caught", any(v["kind"] == "room_closed" for v in violations(base, world(["lab2_closed"]))))
    t("a teacher on leave leaves sections unstaffed", any(v["kind"] == "unstaffed" for v in violations(base, world(["chen_leave"]))))
    t("every option listed fixes its target and adds no violation",
      all(_fixes(base, world(["brooks_pt"]), o) for o in options(base, world(["brooks_pt"]))["options"]))
    t("no certified substitute means no options (abstain)", options(base, world(["green_leave"]))["options"] == [])
    try:
        replay(["brooks_pt"], [{"sec": "S01", "period": 1, "room": "R101", "teacher": "T1"}])
        t("an illegal move is refused on replay", False)
    except ValueError:
        t("an illegal move is refused on replay", True)
    return rows


def _fixes(sched, w, o) -> bool:
    nxt = apply_move(sched, o)
    return not any(v["sec"] == o["sec"] for v in violations(nxt, w)) and len(violations(nxt, w)) < len(violations(sched, w))
