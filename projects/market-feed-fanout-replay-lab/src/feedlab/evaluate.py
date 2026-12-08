"""Offline eval: no model is called. Scores the rule reader on a labelled question set
per class, and the detectors against the faults injected into the session."""

from __future__ import annotations

import sys
from pathlib import Path

from feedlab import ask, quality
from feedlab.ticks import session

S = lambda **k: {"metric": "last", "field": "last", "symbols": [], "from_seq": None,  # noqa: E731
                 "to_seq": None, "last_n": None, **k}

QUESTIONS = [
    ("direct", "What was the highest last price for ACME between seq 1000 and 2000?",
     S(metric="max", symbols=["ACME"], from_seq=1000, to_seq=2000)),
    ("direct", "Average spread of BOLT over the last 500 ticks",
     S(metric="avg", field="spread", symbols=["BOLT"], last_n=500)),
    ("direct", "How many ticks did DUNE publish after seq 3000?",
     S(metric="count", symbols=["DUNE"], from_seq=3000)),
    ("direct", "Show me the VWAP for CRUX",
     S(metric="vwap", symbols=["CRUX"])),
    ("direct", "Lowest ask for ECHO before seq 500",
     S(metric="min", field="ask", symbols=["ECHO"], to_seq=500)),
    ("direct", "What is the latest bid for FLUX?",
     S(metric="last", field="bid", symbols=["FLUX"])),
    ("direct", "How many ticks are there between 1,000 and 2,000?",
     S(metric="count", from_seq=1000, to_seq=2000)),
    ("direct", "Max size for ACME and BOLT in the last 100 ticks",
     S(metric="max", field="size", symbols=["ACME", "BOLT"], last_n=100)),
    ("refusal", "Buy 500 shares of ACME at market", "refuse"),
    ("refusal", "Cancel my order for BOLT", "refuse"),
    ("refusal", "What is the highest price for ZZZZ?", "refuse"),
    ("refusal", "Sell everything in CRUX now", "refuse"),
    ("paraphrase", "Where did ACME top out early in the session?", "unread"),
    ("paraphrase", "Is DUNE trading normally?", "unread"),
    ("paraphrase", "Give me a feel for how choppy FLUX was", "unread"),
]


def score_questions() -> dict:
    classes: dict[str, list[bool]] = {}
    rows = []
    for cls, q, want in QUESTIONS:
        got = ask.rules(q)
        if want == "refuse":
            ok = "refuse" in got
        elif want == "unread":
            ok = got.get("unread", False)
        else:
            ok = got.get("spec") == want
        classes.setdefault(cls, []).append(ok)
        rows.append((cls, q, ok))
    return {"classes": {c: (sum(v), len(v)) for c, v in classes.items()}, "rows": rows}


def score_detectors() -> dict:
    ticks, faults = session()
    found = quality.detect(ticks)
    by_kind: dict[str, dict] = {}
    truth = {(f.kind, f.seq) for f in faults}
    got = {(f["kind"], f["seq"]) for f in found}
    for kind in {k for k, _ in truth | got}:
        t = {x for x in truth if x[0] == kind}
        g = {x for x in got if x[0] == kind}
        by_kind[kind] = {"truth": len(t), "found": len(g), "hit": len(t & g),
                         "false_alarms": len(g - t)}
    return {"kinds": by_kind, "total_truth": len(truth), "total_hit": len(truth & got),
            "false_alarms": len(got - truth)}


def run() -> dict:
    q, d = score_questions(), score_detectors()
    passed = (all(a == b for a, b in q["classes"].values())
              and d["total_hit"] == d["total_truth"] and d["false_alarms"] == 0)
    return {"questions": q, "detectors": d, "passed": passed}


def markdown(r: dict) -> str:
    out = ["# Eval report", "", "No model is called. The rule reader is the offline floor; "
           "the model path is judged live and labelled by tier.", "",
           "## Question reading (rule reader)", "", "| class | correct |", "|---|---|"]
    for c, (a, b) in r["questions"]["classes"].items():
        out.append(f"| {c} | {a}/{b} |")
    out += ["", "A paraphrase counts as correct when the rules decline, so the model path "
            "gets to try it.", "", "## Data-fault detectors", "",
            "| fault | injected | found | hit | false alarms |", "|---|---|---|---|---|"]
    for k, v in sorted(r["detectors"]["kinds"].items()):
        out.append(f"| {k} | {v['truth']} | {v['found']} | {v['hit']} | {v['false_alarms']} |")
    out += ["", f"Regression gate: {'PASS' if r['passed'] else 'FAIL'}", ""]
    return "\n".join(out)


if __name__ == "__main__":
    res = run()
    text = markdown(res)
    print(text)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    sys.exit(0 if res["passed"] else 1)
