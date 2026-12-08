"""Planner cases per class and store invariants. Offline, deterministic, exit 1 on a regression."""

import sys

from btlake import data, engine, planner
from btlake.store import Lake, digest, eod

CASES = [
    ("known-time", "What was AURX's close on 2024-05-20, as we knew it on 2024-05-31?", "close", 100.0),
    ("known-time", "What was the close of AURX on May 20?", "close", 98.4),
    ("known-time", "BLNT close on 2024-05-22 as we knew it on 2024-05-23", "not_known", None),
    ("known-time", "BLNT close on 2024-05-22 as we knew it on 2024-05-29", "close", 41.5),
    ("corporate-action", "What was CRVN's return from 2024-05-31 to 2024-06-04?", "return", 0.0357),
    ("corporate-action", "CRVN return from 2024-05-30 to 2024-05-31", "return", None),
    ("look-ahead", "Rank securities by 2-day return on 2024-05-22 using only what we knew then", "rank", None),
    ("survivorship", "Which securities were listed on 2024-06-10?", "universe", None),
    ("survivorship", "Which securities were listed on 2024-06-17?", "universe", None),
    ("identifier", "Show FJRX close on 2024-05-20", "close", 53.55),
    ("identifier", "Show AX0010001 close on 2024-05-21", "close", 99.6),
    ("abstain", "What was ZQTX close on 2024-05-20?", "abstained", None),
    ("abstain", "AURX close on 2024-09-30", "refused", None),
    ("permission", "Show EMBR close on June 4", "denied", None),
]
EXPECT_COUNT = {"universe": {"2024-06-10": 6, "2024-06-17": 5}}


def _status(q, lake, role="researcher"):
    plan, _ = planner.validate(planner.rule_plan(q, lake), q, lake)
    if plan is None:
        return "refused", None
    return None, engine.run(plan, lake, "agent" if "EMBR" in q else role)


def run(lake: Lake | None = None) -> dict:
    lake = lake or Lake()
    classes: dict[str, dict] = {}
    cases = []
    for cls, q, want, val in CASES:
        refused, res = _status(q, lake)
        if refused:
            got = refused
        else:
            got = res["status"] if res["status"] != "ok" else res["plan"]["op"]
        ok = got == want
        if ok and val is not None and res:
            v = res.get("value", res.get("adjusted_return"))
            ok = v is not None and abs(v - val) < 0.0005
        if ok and res and want == "universe":
            ok = len(res["table"]["rows"]) == EXPECT_COUNT["universe"][res["plan"]["date"]]
        classes.setdefault(cls, {"hit": 0, "of": 0})
        classes[cls]["of"] += 1
        classes[cls]["hit"] += ok
        cases.append({"class": cls, "question": q, "expected": want, "got": got, "ok": ok})
    checks = invariants(lake)
    passed = all(c["ok"] for c in cases) and all(checks.values())
    return {"cases": cases, "classes": classes, "checks": checks, "passed": passed,
            "digest": digest([cases, checks]),
            "note": "Offline rule planner and the SQL engine; the model switch changes only who proposes "
                    "the plan and phrases the answer."}


def invariants(lake: Lake) -> dict[str, bool]:
    days = [d.isoformat() for d in data.bdays()]
    leak = False
    for k in days:
        for r in lake.asof(eod(k)):
            if r["known_at"] > eod(k):
                leak = True
    q = "Rank securities by 2-day return on 2024-05-22 using only what we knew then"
    plan, _ = planner.validate(planner.rule_plan(q, lake), q, lake)
    a, b = engine.run(plan, lake, "researcher"), engine.run(plan, lake, "researcher")
    before = lake.fact_count()
    log = len(lake.log)
    for batch in data.feeds():
        lake.ingest(batch)
    idem = lake.fact_count() == before
    del lake.log[log:]
    pit = engine.run({"op": "close", "security": "AURX", "date": "2024-05-20", "known_asof": "2024-05-31"},
                     lake, "researcher")
    stat = {b["status"] for b in lake.batch_log()}
    bad = [b for b in lake.batch_log() if b["status"] == "quarantined"]
    loaded_bad = lake.db.execute("SELECT COUNT(*) FROM facts WHERE batch_id=?", (bad[0]["batch_id"],)).fetchone()[0]
    ret = engine.run({"op": "return", "security": "CRVN", "start": "2024-05-31", "end": "2024-06-04"},
                     lake, "researcher")
    return {
        "no row used by an as-of query was known after the cutoff (every business day)": not leak,
        "same question twice gives the same result hash": a["digest"] == b["digest"],
        "re-ingesting every batch adds no rows (idempotent)": idem,
        "an old knowledge time still returns the old value after the revision arrived": pit["value"] == 100.0,
        "split-adjusted return is continuous across the split (within 10%)": abs(ret["adjusted_return"]) < 0.1,
        "quarantined and failed batches load no rows": loaded_bad == 0 and {"failed", "quarantined"} <= stat,
    }


if __name__ == "__main__":
    out = run()
    for c in out["cases"]:
        print("PASS" if c["ok"] else "FAIL", c["class"], "|", c["question"], "->", c["got"])
    for k, v in out["checks"].items():
        print("PASS" if v else "FAIL", k)
    print("digest", out["digest"], "passed", out["passed"])
    sys.exit(0 if out["passed"] else 1)
