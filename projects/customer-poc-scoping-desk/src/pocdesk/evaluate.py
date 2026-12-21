"""Check the rule-based pipeline against hand-written expectations for each sample. Passing needs every check."""

from __future__ import annotations

from .charter import charter
from .discover import discover
from .samples import SAMPLES
from .tradestudy import study

EXPECTED = {
    "radar-port": {"source": "matlab", "target": "embedded GPU", "timeline": 10, "eliminated": ["B", "C"], "found_min": 7},
    "legacy-ada": {"source": "ada", "target": "ARM", "timeline": 16, "eliminated": ["C"], "found_min": 5},
    "thin-notes": {"source": None, "target": None, "timeline": None, "eliminated": [], "found_min": 0},
}


def run() -> dict:
    checks = []
    for s in SAMPLES:
        exp = EXPECTED[s["id"]]
        d = discover(s["text"])
        ts = study(d)
        f = d["facts"]
        got = {"source": f.get("source", {}).get("value"), "target": f.get("target", {}).get("value"),
               "timeline": f.get("timeline", {}).get("value"), "eliminated": sorted(c["id"] for c in ts["candidates"] if c["eliminated"])}
        for k, v in got.items():
            checks.append({"sample": s["id"], "field": k, "expected": exp[k], "got": v, "ok": v == exp[k]})
        n = d["coverage"]["found"]
        checks.append({"sample": s["id"], "field": "facts found", "expected": f">= {exp['found_min']}", "got": n, "ok": n >= exp["found_min"]})
        ch = charter(d, ts)
        quotes_ok = all(x["quote"] in s["text"] for x in f.values()) and all(c["quote"] in s["text"] for c in d["constraints"])
        checks.append({"sample": s["id"], "field": "every quote is in the notes", "expected": True, "got": quotes_ok, "ok": quotes_ok})
        if "error" not in ch and ch["days_capacity"] is not None:
            fit = ch["days_planned"] <= ch["days_capacity"] or ch["kernels"] == 0
            checks.append({"sample": s["id"], "field": "plan fits capacity", "expected": True, "got": fit, "ok": fit})
    ok = sum(c["ok"] for c in checks)
    return {"gate_pass": ok == len(checks), "ok": ok, "total": len(checks), "checks": checks}
