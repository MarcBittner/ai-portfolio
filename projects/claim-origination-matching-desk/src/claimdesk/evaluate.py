"""Offline eval with a regression gate: `python -m claimdesk.evaluate` exits 1 below the floor."""

from __future__ import annotations

import math
import sys

from . import narrate, origination
from .data import CLAIMS, MATCH_GOLD, NOTICES, PEOPLE
from .matching import match

CLASSES = ("refer", "needs_info", "decline")
GATE = {"macro_f1": 0.85, "refer_recall": 0.8, "match_accuracy": 1.0, "consent_leaks": 0,
        "memo_validation": 1.0}
PRICE_IN, PRICE_OUT = 1.0, 5.0  # indicative paid-model $ per million tokens
OUT_TOKENS = 90


def baseline(text: str) -> str:
    return "decline" if origination.extract(text).kind == "unknown" else "refer"


def _prf(pairs: list[tuple[str, str]], cls: str) -> dict:
    tp = sum(1 for g, p in pairs if g == cls and p == cls)
    fp = sum(1 for g, p in pairs if g != cls and p == cls)
    fn = sum(1 for g, p in pairs if g == cls and p != cls)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3),
            "support": tp + fn}


def _score(pairs: list[tuple[str, str]]) -> dict:
    per = {c: _prf(pairs, c) for c in CLASSES}
    return {"per_class": per, "macro_f1": round(math.fsum(per[c]["f1"] for c in CLASSES) / 3, 3),
            "accuracy": round(sum(g == p for g, p in pairs) / len(pairs), 3)}


def cost(cases: list[origination.Case]) -> dict:
    toks = []
    for c in cases:
        if c.verdict == "refer":
            toks.append((len(narrate.facts_prompt(c, for_model=True) + narrate.SYSTEM) // 4, OUT_TOKENS))
    n = len(cases)
    full_in = sum(len(narrate.facts_prompt(c, for_model=True) + narrate.SYSTEM) // 4 for c in cases)
    tri_in = sum(t[0] for t in toks)

    def usd(tin: int, tout: int) -> float:
        return (tin * PRICE_IN + tout * PRICE_OUT) / 1_000_000 / n * 1000

    return {"notices": n, "llm_calls_with_triage": len(toks), "llm_calls_without": n,
            "usd_per_1000_with_triage": round(usd(tri_in, OUT_TOKENS * len(toks)), 4),
            "usd_per_1000_without_triage": round(usd(full_in, OUT_TOKENS * n), 4),
            "gateway_usd_per_1000": 0.0}


def run() -> dict:
    cases = [origination.run(n["text"]) for n in NOTICES]
    gold = [n["gold"] for n in NOTICES]
    desk = _score(list(zip(gold, [c.verdict for c in cases], strict=True)))
    base = _score(list(zip(gold, [baseline(n["text"]) for n in NOTICES], strict=True)))
    misses = [{"notice": n["id"], "gold": n["gold"], "got": c.verdict, "reason": c.reason}
              for n, c in zip(NOTICES, cases, strict=True) if n["gold"] != c.verdict]

    ok = leaks = 0
    for (pid, cl), want in MATCH_GOLD.items():
        r = next(x for x in match(pid, list(PEOPLE[pid]["sources"]))["results"] if x["claim"] == cl)
        ok += r["status"] == want
    for pid in PEOPLE:
        for drop in PEOPLE[pid]["sources"]:
            granted = [s for s in PEOPLE[pid]["sources"] if s != drop]
            out = match(pid, granted)
            leaks += sum(1 for e in out["access_log"] if e["source"] == drop)
            leaks += sum(1 for r in out["results"] if r["source"] == drop and r["status"] != "locked")
    valid = sum(narrate.validate(narrate.template_memo(c), c, narrate.facts_prompt(c)) is None
                for c in cases)
    result = {
        "origination": {"desk": desk, "keyword_baseline": base, "misses": misses,
                        "n": len(NOTICES)},
        "matching": {"cases": len(MATCH_GOLD), "accuracy": round(ok / len(MATCH_GOLD), 3),
                     "consent_leaks": leaks, "claims": len(CLAIMS)},
        "memo_validation": round(valid / len(cases), 3),
        "cost": cost(cases),
    }
    rec = result["origination"]["desk"]["per_class"]["refer"]["recall"]
    result["gate"] = {
        "macro_f1": desk["macro_f1"] >= GATE["macro_f1"],
        "refer_recall": rec >= GATE["refer_recall"],
        "match_accuracy": result["matching"]["accuracy"] >= GATE["match_accuracy"],
        "consent_leaks": leaks <= GATE["consent_leaks"],
        "memo_validation": result["memo_validation"] >= GATE["memo_validation"],
    }
    result["passed"] = all(result["gate"].values())
    return result


def main() -> int:
    r = run()
    o = r["origination"]
    print(f"origination over {o['n']} notices")
    for name in ("desk", "keyword_baseline"):
        s = o[name]
        print(f"  {name}: macro-F1 {s['macro_f1']}  accuracy {s['accuracy']}")
        for c in CLASSES:
            p = s["per_class"][c]
            print(f"    {c:<11} P {p['precision']:.2f}  R {p['recall']:.2f}  F1 {p['f1']:.2f}  n={p['support']}")
    for m in o["misses"]:
        print(f"  miss {m['notice']}: gold {m['gold']}, got {m['got']}")
    print(f"matching: accuracy {r['matching']['accuracy']} over {r['matching']['cases']} pairs, "
          f"consent leaks {r['matching']['consent_leaks']}")
    print(f"memo validation: {r['memo_validation']}")
    print(f"gate: {r['gate']} -> {'PASS' if r['passed'] else 'FAIL'}")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
