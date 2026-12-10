"""Offline eval: every pipeline through the search, every bad proposal through the guard."""

from __future__ import annotations

import json

from gamecost import pipelines
from gamecost.cases import BAD_PROPOSALS, EXPECTED
from gamecost.pipelines import Setting
from gamecost.replay import Rejected, verify
from gamecost.tuner import search


def run() -> dict:
    rows = []
    for p in pipelines.PIPELINES:
        found = search(p)
        best = found["best"]
        got = "change" if best else "leave"
        ok = got == EXPECTED[p.name]
        if best:
            ok = ok and best["completeness"] >= p.completeness_slo \
                and best["freshness_p95_min"] <= p.freshness_slo_min
        rows.append({"pipeline": p.name, "expected": EXPECTED[p.name], "got": got,
                     "saving_pct": best["saving_pct"] if best else None, "pass": ok})
    bad = []
    for b in BAD_PROPOSALS:
        p = pipelines.get(b["pipeline"])
        try:
            verify(p, Setting(**b["proposal"]))
            bad.append({"label": b["label"], "rejected": False, "reason": ""})
        except Rejected as exc:
            bad.append({"label": b["label"], "rejected": True, "reason": str(exc)})
    passed = sum(r["pass"] for r in rows) + sum(b["rejected"] for b in bad)
    total = len(rows) + len(bad)
    return {"pipelines": rows, "bad_proposals": bad, "passed": passed, "total": total,
            "gate": passed == total}


if __name__ == "__main__":
    out = run()
    print(json.dumps(out, indent=2))
    raise SystemExit(0 if out["gate"] else 1)
