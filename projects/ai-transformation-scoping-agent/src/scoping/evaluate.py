"""Offline eval, reproducible to the digit: extraction vs hand-written truth, ranking vs a most-hours baseline,
prototype gates, and fault injection (a channel's messages re-encoded) against the diagnosis."""
from __future__ import annotations

import json
import random
import sys
from typing import Any

from . import prototype as P
from .data import CLASSES, CUSTOMERS, PROCESSES, SOURCES, samples
from .extract import extract, grounded
from .score import rank

UNSEEN = [
    ("We process around 80 purchase requests per day and each one takes 10 minutes to check. About 7% come back wrong. "
     "The approval rules are documented in the buying policy. Past requests can be exported from the procurement tool, which has a webhook.",
     {"per_week": 400, "minutes": 10, "error_pct": 7, "rules": True, "data": True, "api": True, "judgment": False, "regulated": False}),
    ("Roughly 2,000 support tickets a month reach the helpdesk, and an agent spends 8 minutes per ticket. "
     "Nothing is written down: it depends on who is on shift. There is no history we can use. The ticket tool has no API.",
     {"per_week": 462, "minutes": 8, "error_pct": None, "rules": False, "data": False, "api": False, "judgment": True, "regulated": False}),
    ("Analysts review 60 supplier contracts a week at 45 minutes for each contract. 12% are escalated. "
     "Reviews follow the contract checklist. The contracts are regulated and audited. Prior reviews are stored in the contract system, which has an API.",
     {"per_week": 60, "minutes": 45, "error_pct": 12, "rules": True, "data": True, "api": True, "judgment": False, "regulated": True}),
]
EXPECTED_PICK = {"ridgeway": "ap_inbox", "calder": "referral_intake", "pinecrest": "claims_mail"}
FIELDS = ["per_week", "minutes", "error_pct", "rules", "data", "api", "judgment", "regulated"]


def eval_extraction() -> dict[str, Any]:
    hit = {k: 0 for k in FIELDS}
    n = 0
    ungrounded = 0
    wrong = []
    for cid, procs in PROCESSES.items():
        for p in procs:
            f = extract(p["text"])
            n += 1
            ungrounded += not grounded(f)
            for k in FIELDS:
                got = f[k]["value"] if k in f else None
                want = p["truth"][k]
                ok = got == want if isinstance(want, bool) else got is not None and abs(got - want) <= max(1, 0.02 * want)
                hit[k] += ok
                if not ok:
                    wrong.append({"process": f"{cid}/{p['id']}", "field": k, "got": got, "want": want})
    total = n * len(FIELDS)
    return {"processes": n, "accuracy": round(sum(hit.values()) / total, 3), "per_field": {k: round(v / n, 3) for k, v in hit.items()},
            "ungrounded_values": ungrounded, "wrong": wrong}


def eval_unseen() -> dict[str, Any]:
    hit = n = 0
    wrong = []
    for text, truth in UNSEEN:
        f = extract(text)
        for k in FIELDS:
            n += 1
            want = truth[k]
            got = f[k]["value"] if k in f else None
            ok = got == want if (isinstance(want, bool) or want is None) else got is not None and abs(got - want) <= max(1, 0.02 * want)
            hit += ok
            if not ok:
                wrong.append({"field": k, "got": got, "want": want})
    return {"write_ups": len(UNSEEN), "accuracy": round(hit / n, 3), "wrong": wrong}


def eval_ranking() -> dict[str, Any]:
    rows = []
    for cid in CUSTOMERS:
        r = rank(cid)
        rows.append({"customer": cid, "pick": r["pick"], "expected": EXPECTED_PICK[cid], "ok": r["pick"] == EXPECTED_PICK[cid],
                     "baseline_pick": r["most_hours_pick"], "baseline_ok": r["most_hours_pick"] == EXPECTED_PICK[cid]})
    return {"rows": rows, "scored_correct": sum(r["ok"] for r in rows), "baseline_correct": sum(r["baseline_ok"] for r in rows), "n": len(rows),
            "note": "Expected picks are hand-labelled: the highest-value candidate that also has a labelled history and written rules."}


def eval_gates() -> dict[str, Any]:
    rows = []
    for cid, fixed, expect in [("ridgeway", False, True), ("calder", False, True), ("pinecrest", False, False), ("pinecrest", True, True)]:
        v = P.validate(cid, P.train(cid, fixed))
        rows.append({"case": f"{cid}{' after fix' if fixed else ''}", "ready": v["ready"], "expected_ready": expect, "ok": v["ready"] == expect,
                     "precision": v["metrics"]["precision"], "automation": v["metrics"]["automation"]})
    return {"rows": rows, "false_ready": sum(r["ready"] and not r["expected_ready"] for r in rows), "passed": sum(r["ok"] for r in rows), "n": len(rows)}


def _recode(rows: list[dict[str, str]], cid: str, src: str, seed: str) -> list[dict[str, str]]:
    r = random.Random(seed)
    pool = ["hpt", "wuy", "gfe", "mck", "yso"]
    names = list(CLASSES[cid])
    return [{**x, "text": f"REF {r.randint(10000, 99999)} CLS {pool[names.index(x['label'])]} AMT {r.randint(100, 9999)} FLG N"}
            if x["source"] == src else x for x in rows]


def eval_fault_injection() -> dict[str, Any]:
    rows = []
    for cid in CUSTOMERS:
        model = P.train(cid, with_fix=cid == "pinecrest")
        for src in SOURCES[cid]["train"]:
            hold = _recode(samples(cid, "holdout"), cid, src, f"{cid}/{src}")
            v = P.validate(cid, model, hold)
            d = P.diagnose(cid, model, v, hold)
            rows.append({"case": f"{cid}: {src} re-encoded", "gate_failed": not v["ready"], "diagnosed": d["source"],
                         "ok": (not v["ready"]) and d["cause"] == "input_drift" and d["source"] == src})
    return {"rows": rows, "caught": sum(r["gate_failed"] for r in rows), "diagnosed_correctly": sum(r["ok"] for r in rows), "n": len(rows)}


def run() -> dict[str, Any]:
    ex, rk, gt, fi, un = eval_extraction(), eval_ranking(), eval_gates(), eval_fault_injection(), eval_unseen()
    gate = (ex["accuracy"] >= 0.95 and un["accuracy"] >= 0.8 and ex["ungrounded_values"] == 0 and rk["scored_correct"] == rk["n"] and gt["passed"] == gt["n"]
            and gt["false_ready"] == 0 and fi["diagnosed_correctly"] == fi["n"])
    return {"gate_pass": gate, "extraction": ex, "unseen": un, "ranking": rk, "gates": gt, "faults": fi,
            "note": "Synthetic messages are cleaner than a real export; expect lower numbers on real data. Offline only: no model is called here."}


if __name__ == "__main__":
    out = run()
    json.dump(out, sys.stdout, indent=1)
    sys.exit(0 if out["gate_pass"] else 1)
