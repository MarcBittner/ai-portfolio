"""Plants each mistake, runs the tests, and says which wrong numbers would have reached the client."""
import threading
from functools import lru_cache

from . import fit, testfile
from .checks import Test, Wrong, check_names
from .programs import BY_ID, PROGRAMS, Program
from .suggest import Offer, offers, spend
from .warehouse import Warehouse

_building = threading.Lock()


@lru_cache(maxsize=len(PROGRAMS))
def _built(program: str) -> tuple[Warehouse, list[tuple[Test, int]], tuple[int, int]]:
    w = Warehouse(BY_ID[program])
    fitting, counts = fit.stored(program)
    return w, fitting, counts


def built(program: str):
    # One at a time: two first visitors must not build the same warehouse twice.
    with _building:
        return _built(program)


def files() -> dict[str, str]:
    return {p.id: p.text("schema.yml") for p in PROGRAMS}


def change(now: dict[str, tuple[float, ...]], then: dict[str, tuple[float, ...]], measures) -> dict:
    """How far the report is off: the totals, and the county that is off the most."""
    totals = []
    for i, (_, label) in enumerate(measures):
        a, b = sum(v[i] for v in now.values()), sum(v[i] for v in then.values())
        totals.append({"label": label, "right": round(a, 2), "wrong": round(b, 2), "percent": _off(a, b)})
    rows = []
    zero = (0.0,) * len(measures)
    for name in sorted(now.keys() | then.keys()):
        a, b = now.get(name, zero), then.get(name, zero)
        off = max(abs(_off(x, y)) for x, y in zip(a, b, strict=True))
        if off > 0:
            rows.append({"county": name, "right": [round(x, 2) for x in a], "wrong": [round(x, 2) for x in b], "off": off})
    rows.sort(key=lambda r: -r["off"])
    return {"totals": totals, "counties": rows[:6], "more": max(0, len(rows) - 6), "off": max([abs(t["percent"]) for t in totals] + [r["off"] for r in rows[:1]])}


def _off(right: float, wrong: float) -> float:
    if right == wrong:
        return 0.0
    return round((wrong - right) * 100 / right, 1) if right else 100.0


def diff(p: Program, fault) -> dict | None:
    return {"file": fault.model + ".sql", "old": fault.old.strip("\n"), "new": fault.new.strip("\n")} if fault.model else None


def review(given: dict[str, str], tolerance: float, hours: float) -> dict:
    if not 0 <= tolerance <= 100:
        raise Wrong("The tolerance must be from 0 to 100 percent.")
    if not 0 <= hours <= 80:
        raise Wrong("The hours must be from 0 to 80.")
    if set(given) - set(BY_ID):
        raise Wrong("There is a test file for a program that is not here.")
    out, choice, weights, fits = [], [], [], []
    for p in PROGRAMS:
        w, fitting, (tried, wolf) = built(p.id)
        text = given.get(p.id)
        try:
            tests, skipped = testfile.read(p.text("schema.yml") if text is None else text)
            for t in tests:
                check_names(t, w.columns)
        except Wrong as e:
            raise Wrong(f"{p.name}: {e}") from None
        red = [t for t in tests if w.failures(t, w.now)]
        noisy = [t for t in tests if t not in red and any(w.failures(t, s) for s in w.good[1:-1])]
        able = [t for t in tests if t not in red]
        right = w.report(w.now)
        faults, missed, idle = [], 0, set(able)
        for i, f in enumerate(p.faults):
            hits = [t for t in able if w.failures(t, w.bad[f.id])]
            idle -= set(hits)
            stop = [t for t in hits if not t.warn]
            effect = change(right, w.report(w.bad[f.id]), p.measures)
            state = "caught" if stop else "harmless" if effect["off"] <= tolerance else "warned" if hits else "missed"
            if state in ("warned", "missed"):
                missed |= 1 << i
            faults.append({"id": f.id, "title": f.title, "story": f.story, "seen": f.seen, "state": state, "by": [t.label for t in stop or hits],
                           "effect": effect, "diff": diff(p, f), "table": f.table, "silent": not any(m >> i & 1 for _, m in fitting)})
        mine = [(t, m) for t, m in fitting if m & missed and t not in tests]
        # Tests that see the same mistakes are equal here, so the simplest one stands for them.
        distinct: dict[int, Test] = {}
        for t, m in mine:
            distinct.setdefault(m & missed, t)
        fits.append(list(distinct.values()))
        choice.append(offers(list(distinct), [t.minutes for t in distinct.values()], missed))
        weights.append([f.seen for f in p.faults])
        reach = [f for f in faults if f["state"] in ("warned", "missed")]
        out.append({"id": p.id, "name": p.name, "owner": p.owner, "tests": len(tests), "green": len(tests) - len(red), "red": [t.label for t in red],
                    "noisy": [t.label for t in noisy], "idle": [t.label for t in tests if t in idle], "skipped": skipped, "tried": tried, "wolf": wolf, "faults": faults,
                    "reach": len(reach), "yearly": sum(f["seen"] for f in reach), "worst": max(reach, key=lambda f: f["effect"]["off"], default={}).get("id")})
    plan = spend(choice, weights, int(hours * 60))
    whole = spend(choice, weights, 40 * 60)
    for view, picks, offer, all_offer in zip(out, fits, plan, whole, strict=True):
        view["plan"] = _plan(view, picks, offer)
        view["all"] = _plan(view, picks, all_offer)
    return {"programs": out, "tests": sum(v["tests"] for v in out), "green": sum(v["green"] for v in out), "planted": sum(len(v["faults"]) for v in out),
            "reach": sum(v["reach"] for v in out), "yearly": sum(v["yearly"] for v in out), "after": sum(v["yearly"] - v["plan"]["gain"] for v in out),
            "minutes": sum(o.minutes for o in plan), "template": _template(fits, whole)}


def _plan(view: dict, picks: list[Test], offer: Offer) -> dict:
    tests = []
    for i in offer.tests:
        t = picks[i]
        w, *_ = built(view["id"])
        sees = [f.title for f in w.program.faults if w.failures(t, w.bad[f.id])]
        tests.append({"label": t.label, "minutes": t.minutes, "sees": sees, "yaml": testfile.add("", [t])})
    gained = [f for i, f in enumerate(view["faults"]) if offer.mask >> i & 1]
    return {"minutes": offer.minutes, "tests": tests, "gain": sum(f["seen"] for f in gained), "faults": [f["title"] for f in gained]}


def _template(fits: list[list[Test]], whole: list[Offer]) -> list[dict]:
    """Kinds of test that more than one program needs: these belong in the starting point of the next program."""
    used: dict[str, set[str]] = {}
    for p, picks, offer in zip(PROGRAMS, fits, whole, strict=True):
        for i in offer.tests:
            t = picks[i]
            per = ", per county" if any(k in t.options for k in ("by", "group_by", "group_by_columns")) else ""
            used.setdefault(t.kind.split(".")[-1] + per, set()).add(p.name)
    return [{"kind": k, "programs": sorted(v)} for k, v in sorted(used.items(), key=lambda x: -len(x[1])) if len(v) > 1]


def add_planned(given: dict[str, str], tolerance: float, hours: float, program: str | None) -> dict[str, str]:
    """The test files with this week's tests written in."""
    texts = {**files(), **given}
    r = review(given, tolerance, hours)
    for v in r["programs"]:
        if v["plan"]["tests"] and program in (None, v["id"]):
            wanted = {t["label"] for t in v["plan"]["tests"]}
            _, fitting, _ = built(v["id"])
            picks = {}
            for t, _ in fitting:
                if t.label in wanted:
                    picks.setdefault(t.label, t)
            texts[v["id"]] = testfile.add(texts[v["id"]], list(picks.values()))
    return texts
