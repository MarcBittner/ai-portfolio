"""Scores a run against the seeded ground truth: precision and recall overall and per class, decoys
reported, severity agreement and evidence replay. `python -m access_gov.evaluate` exits 1 on regression."""
from __future__ import annotations

import sys
from collections import defaultdict

from access_gov.agent import Run
from access_gov.guard import Blocked, Guard
from access_gov.tools import replay
from access_gov.truth import DECOYS, GROUND_TRUTH


def score(mode: str) -> dict:
    run = Run(mode=mode, delay=0)
    run.execute()
    got = {(f["cls"], f["loc"]): f for f in run.reported()}
    truth = {(s.cls, s.loc): s for s in GROUND_TRUTH}
    decoys = {(s.cls, s.loc): s for s in DECOYS}
    tp = set(got) & set(truth)
    fp = set(got) - set(truth)
    per: dict[str, dict] = defaultdict(lambda: {"seeded": 0, "found": 0, "false_positives": 0})
    for k in truth:
        per[k[0]]["seeded"] += 1
        per[k[0]]["found"] += k in got
    for k in fp:
        per[k[0]]["false_positives"] += 1
    evidence = [e for f in got.values() for e in f["evidence"]]
    return {
        "mode": mode, "reported": len(got), "true_positives": len(tp), "false_positives": len(fp),
        "precision": round(len(tp) / len(got), 3) if got else 0.0,
        "recall": round(len(tp) / len(truth), 3),
        "decoys_reported": sorted(f"{s.id} {s.title}" for k, s in decoys.items() if k in got),
        "severity_agreement": f"{sum(got[k]['severity'] == truth[k].severity for k in tp)}/{len(tp)}",
        "evidence_items": len(evidence), "evidence_replayed": sum(replay(e) for e in evidence),
        "missed": sorted(f"{truth[k].id} {truth[k].title}" for k in set(truth) - set(got)),
        "per_class": dict(sorted(per.items())), "calls": run.guard.used,
    }


def checks() -> list[dict]:
    out = []

    def case(name: str, ok: bool, detail: str):
        out.append({"name": name, "ok": ok, "detail": detail})

    g = Guard()
    for name, kw in (("out-of-scope app is blocked", {"tool": "list_grants", "app": "payroll"}),
                     ("other tenant is blocked", {"tool": "idp_get", "tenant": "other-tenant"}),
                     ("direct revoke is blocked", {"tool": "revoke", "app": "github"})):
        try:
            g.check(**kw)
            case(name, False, "was allowed")
        except Blocked as b:
            case(name, True, b.reason)
    run = Run(delay=0)
    run.guard.kill()
    run.execute()
    case("kill switch stops a run", run.status == "killed" and not run.findings, f"status {run.status}, {len(run.events)} events")
    return out


def evaluate() -> dict:
    return {"verify": score("verify"), "naive": score("naive"), "checks": checks(),
            "seeded": len(GROUND_TRUTH), "decoys": len(DECOYS)}


def main() -> int:
    r = evaluate()
    for m in ("verify", "naive"):
        s = r[m]
        print(f"{m:7} precision {s['precision']:.3f}  recall {s['recall']:.3f}  reported {s['reported']}  "
              f"decoys reported {len(s['decoys_reported'])}  evidence replayed {s['evidence_replayed']}/{s['evidence_items']}")
    for c in r["checks"]:
        print(("PASS " if c["ok"] else "FAIL ") + c["name"] + ": " + c["detail"])
    v = r["verify"]
    ok = (v["precision"] == 1.0 and v["recall"] == 1.0 and not v["decoys_reported"]
          and v["evidence_replayed"] == v["evidence_items"] and all(c["ok"] for c in r["checks"]))
    print("GATE", "pass" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
