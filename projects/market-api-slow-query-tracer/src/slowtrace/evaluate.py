"""Replays every injected fault with different symbols and time ranges and scores the code path, not a model."""

from __future__ import annotations

from . import api_under_test as app
from . import attribute, slo, trial

TRUTH = {"dropped_index": ("slow_query", True), "lookup_loop": ("query_loop", True), "huge_response": ("encoding", True),
         "bad_network": ("network", True), "short_blip": ("network", False)}
RUNS = 10
PER_RUN = 8


def run() -> dict:
    rows = []
    for key, (cause, should_page) in TRUTH.items():
        sc = app.SCENARIOS[key]
        named = paged = fixed = wrong_refused = 0
        for n in range(RUNS):
            traces = [app.request(sc, n * PER_RUN + i) for i in range(PER_RUN)]
            found = attribute.attribute(traces)
            worst = next(t for t in traces if t["trace_id"] == found["trace_id"])
            named += found["cause"] == cause
            paged += slo.evaluate(traces, sc.bad_minutes)["page"] == should_page
            fixed += trial.try_fix(sc, worst, attribute.FIX_FOR[cause])["passed"]
            wrong_refused += all(not trial.try_fix(sc, worst, f)["passed"] for f in attribute.FIXES if f != attribute.FIX_FOR[cause])
        rows.append({"fault": sc.title, "cause_named": f"{named}/{RUNS}", "paging_right": f"{paged}/{RUNS}",
                     "right_fix_passes": f"{fixed}/{RUNS}", "wrong_fixes_rejected": f"{wrong_refused}/{RUNS}",
                     "all_correct": named == paged == fixed == wrong_refused == RUNS})
    return {"rows": rows, "passed": all(r["all_correct"] for r in rows),
            "note": "Faults are injected into synthetic data, so this shows the rules tell these five apart. It says nothing about faults not listed."}


if __name__ == "__main__":
    report = run()
    for row in report["rows"]:
        print(row)
    raise SystemExit(0 if report["passed"] else 1)
