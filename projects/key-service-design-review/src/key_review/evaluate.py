"""Offline eval: defects seeded into a sound design, scored per check and on the verdict.

Labels are the mutations applied (or hand-labelled for the three RFCs), never the rubric output.
The expected verdict is restated here from the severity table so a threshold change shows up.
"""

from __future__ import annotations

import copy
import random
from typing import Any

from .checks import BY_ID
from .data import RFCS, good_design
from .review import review

MUT: dict[str, Any] = {
    "KEY-EXPORT": lambda d: d["keys"].update(exportable=True),
    "KEY-STORE": lambda d: d["keys"].update(storage="software"),
    "ATTEST": lambda d: d["attestation"].update(verified_before_release=False),
    "QUORUM": lambda d: d["signing"].update(approvals_required=1),
    "POLICY-DEFAULT": lambda d: d["policy"].update(default="allow"),
    "POLICY-OVERRIDE": lambda d: d["policy"]["admin_override"].update(alerts=False),
    "AUTH": lambda d: d["signing"].update(replay_protection=False),
    "RATE": lambda d: d["signing"].update(rate_limit_per_key=False),
    "TENANT": lambda d: d["keys"].update(per_tenant=False),
    "BACKUP-SPLIT": lambda d: d["backup"].update(holder_teams=["ops"]),
    "RESTORE": lambda d: d["backup"].update(restore_drill_days=400),
    "ROTATION": lambda d: d["rotation"].update(days=None),
    "AUDIT": lambda d: d["audit"].update(external_sink=False),
    "LOGS": lambda d: d["logging"].update(redaction=False),
    "ROLLOUT": lambda d: d["rollout"].update(rollback_plan=False),
    "SUPPLY": lambda d: d["supply_chain"].update(signed_builds=False),
    "TESTS": lambda d: d["testing"].update(threat_model=False),
    "INCIDENT": lambda d: d["incident"].update(revoke_minutes=240),
}
HAND_LABELS = {
    "enclave-signer": ["ROTATION", "TESTS"],
    "tx-signer-v2": ["KEY-EXPORT", "TENANT", "QUORUM", "POLICY-DEFAULT", "LOGS", "AUDIT", "ROLLOUT"],
    "key-backup-rework": ["BACKUP-SPLIT", "RESTORE", "AUDIT", "INCIDENT"],
}


def expected_verdict(ids: list[str]) -> str:
    sev = [BY_ID[i].severity for i in ids]
    if "critical" in sev or sev.count("high") >= 3:
        return "HOLD"
    return "SHIP WITH CONDITIONS" if ids else "SHIP"


def cases(n: int = 30) -> list[dict[str, Any]]:
    out = [{**copy.deepcopy(r), "labels": sorted(HAND_LABELS[r["id"]])} for r in RFCS.values()]
    rng = random.Random(11)
    out.append({"id": "clean", "design": good_design(), "title": "clean", "labels": []})
    for i in range(n):
        ids = rng.sample(sorted(MUT), rng.choice([1, 2, 3, 4]))
        if {"KEY-STORE", "ATTEST"} <= set(ids):
            ids.remove("ATTEST")
        d = good_design()
        for m in ids:
            MUT[m](d)
        out.append({"id": f"case{i:02d}", "title": "seeded", "design": d, "labels": sorted(ids)})
    return out


def run() -> dict[str, Any]:
    tp = dict.fromkeys(BY_ID, 0)
    fp, fn = dict(tp), dict(tp)
    ok_verdict, wrong = 0, []
    cs = cases()
    for c in cs:
        r = review(c)
        found, want = set(r["failed"]), set(c["labels"])
        for i in BY_ID:
            tp[i] += i in found and i in want
            fp[i] += i in found and i not in want
            fn[i] += i not in found and i in want
        if r["verdict"] == expected_verdict(c["labels"]):
            ok_verdict += 1
        else:
            wrong.append({"case": c["id"], "verdict": r["verdict"]})
        if found != want:
            wrong.append({"case": c["id"], "missed": sorted(want - found), "invented": sorted(found - want)})
    rows = []
    for i in BY_ID:
        p = tp[i] / (tp[i] + fp[i]) if tp[i] + fp[i] else 1.0
        rc = tp[i] / (tp[i] + fn[i]) if tp[i] + fn[i] else 1.0
        rows.append({"check": i, "seeded": tp[i] + fn[i], "precision": round(p, 3), "recall": round(rc, 3)})
    stp, sfp, sfn = sum(tp.values()), sum(fp.values()), sum(fn.values())
    precision, recall = stp / (stp + sfp), stp / (stp + sfn)
    gate = {"min_precision": 0.95, "min_recall": 0.95, "min_verdict_accuracy": 1.0}
    out = {"cases": len(cs), "seeded_defects": stp + sfn, "precision": round(precision, 3),
           "recall": round(recall, 3), "verdict_accuracy": round(ok_verdict / len(cs), 3),
           "per_check": rows, "wrong": wrong, "gate": gate}
    out["gate_passed"] = (precision >= gate["min_precision"] and recall >= gate["min_recall"]
                          and out["verdict_accuracy"] >= gate["min_verdict_accuracy"])
    return out


if __name__ == "__main__":
    r = run()
    print(f"cases={r['cases']} seeded={r['seeded_defects']} precision={r['precision']} recall={r['recall']} "
          f"verdict_accuracy={r['verdict_accuracy']} gate={'PASS' if r['gate_passed'] else 'FAIL'}")
    for row in r["per_check"]:
        print(f"  {row['check']:<16} seeded={row['seeded']:<3} P={row['precision']:.2f} R={row['recall']:.2f}")
    for w in r["wrong"]:
        print("  WRONG", w)
    raise SystemExit(0 if r["gate_passed"] else 1)
