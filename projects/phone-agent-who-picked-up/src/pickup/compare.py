"""All 60 calls at one listening time, set against the starting time, call by call."""

from functools import lru_cache
from math import comb

from .calls import CALLS, KINDS
from .labels import KINDS as NAMES
from .replay import START_LISTEN, replay


def sign_test(mended, broken):
    """Chance of a split at least this lopsided if a changed call were as likely to go either way."""
    n = mended + broken
    if not n:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(mended, broken) + 1)) / 2**n)


def grade(result):
    """2 clean, 1 got there after a wrong turn, 0 failed."""
    return 0 if not result["reached"] else 1 if result["wrong_turn"] else 2


GRADES = ("failed", "got through after a wrong turn", "clean")


def reason(result):
    turn = result["wrong_turn"]
    if not turn:
        return "nothing went wrong"
    if turn["kind"] == "name":
        told = ", ".join(c["what"] for c in turn["cues"])
        return f"at {turn['at']} s it took the {NAMES[turn['was']]} for a {NAMES[turn['took']]}, told by {told}"
    return f"at {turn['at']} s {turn['text']}"


def _table(results):
    rows = []
    for kind in KINDS:
        taken = [s["taken"] for r in results for s in r["stretches"] if s["truth"] == kind]
        rows.append({
            "kind": kind, "name": NAMES[kind], "stretches": len(taken),
            "right": taken.count(kind),
            "as_person": sum(t == "person" for t in taken) if kind != "person" else 0,
            "as_machine": sum(t not in (kind, "person", None) for t in taken),
            "unnamed": taken.count(None),
        })
    return rows


def _silence(results):
    """What the wait before speaking costs the people on the line."""
    waits = [w for r in results for w in r["waits"]]
    return {"average": round(sum(waits) / len(waits), 1), "hellos": sum(r["hellos"] for r in results),
            "hung_up": sum(r["why"].startswith(("the person hung up: the line stayed silent", "the person hung up. The agent had asked")) for r in results)}


@lru_cache(maxsize=32)
def run_all(listen):
    now = [replay(c, listen) for c in CALLS]
    before = [replay(c, START_LISTEN) for c in CALLS]
    mended, broken = [], []
    for old, new in zip(before, now, strict=True):
        if grade(old) == grade(new):
            continue
        better = grade(new) > grade(old)
        (mended if better else broken).append(
            {"number": new["number"], "clinic": new["clinic"], "title": new["title"], "split": new["split"],
             "from": GRADES[grade(old)], "to": GRADES[grade(new)], "reason": reason(old if better else new)})
    p = sign_test(len(mended), len(broken))
    if not mended and not broken:
        verdict = "same"
    elif p >= 0.05:
        verdict = "close"
    else:
        verdict = "better" if len(mended) > len(broken) else "worse"
    tables = []
    for split in ("build", "set aside"):
        group = [r for r in now if r["split"] == split]
        tables.append({"split": split, "calls": len(group), "reached": sum(r["reached"] for r in group),
                       "clean": sum(grade(r) == 2 for r in group),
                       "rows": _table(group)})
    return {
        "listen": listen, "start": START_LISTEN, "calls": len(now), "reached": sum(r["reached"] for r in now),
        "wrong_turns": sum(bool(r["wrong_turn"]) for r in now),
        "mended": mended, "broken": broken, "silence": {"now": _silence(now), "start": _silence(before)}, "p": round(p, 3), "verdict": verdict, "tables": tables,
        "outcomes": {r["number"]: r["outcome"] for r in now},
    }
