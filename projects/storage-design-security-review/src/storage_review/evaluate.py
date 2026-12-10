"""Offline eval over the labelled cases, per flaw class. Core cases gate; held-out ones report."""

from __future__ import annotations

from typing import Any

from .cases import CORE, HELD_OUT
from .review import review
from .rules import BY_ID

GATE = {"min_precision": 0.9, "min_recall": 0.9}


def score(cases: list[tuple[str, str, set[str]]]) -> dict[str, Any]:
    tp = dict.fromkeys(BY_ID, 0)
    fp, fn = dict(tp), dict(tp)
    wrong = []
    for cid, text, want in cases:
        got = set(review(text)["flaws"])
        for i in BY_ID:
            tp[i] += i in got and i in want
            fp[i] += i in got and i not in want
            fn[i] += i not in got and i in want
        if got != want:
            wrong.append({"case": cid, "missed": sorted(want - got), "extra": sorted(got - want)})
    t, p, n = sum(tp.values()), sum(fp.values()), sum(fn.values())
    per = [{"flaw": i, "labelled": tp[i] + fn[i], "found": tp[i], "false_alarms": fp[i]} for i in BY_ID]
    return {"cases": len(cases), "labelled": t + n, "found": t, "false_alarms": p,
            "precision": round(t / (t + p), 3) if t + p else 1.0,
            "recall": round(t / (t + n), 3) if t + n else 1.0, "per_flaw": per, "wrong": wrong}


def run() -> dict[str, Any]:
    core, held = score(CORE), score(HELD_OUT)
    passed = core["precision"] >= GATE["min_precision"] and core["recall"] >= GATE["min_recall"]
    return {"core": core, "held_out": held, "gate": GATE, "gate_passed": passed}


if __name__ == "__main__":
    r = run()
    for name in ("core", "held_out"):
        s = r[name]
        print(f"{name}: cases={s['cases']} precision={s['precision']} recall={s['recall']}")
        for w in s["wrong"]:
            print("  WRONG", w)
    print("gate", "PASS" if r["gate_passed"] else "FAIL")
    raise SystemExit(0 if r["gate_passed"] else 1)
