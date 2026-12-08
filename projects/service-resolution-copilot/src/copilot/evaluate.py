"""Offline eval, no model. Retrieval quality per mode, abstention on tickets with no matching case,
redaction recall and the reply validator. Run: python -m copilot.evaluate (exit 1 below the gate)."""
from __future__ import annotations

import math
import sys

from copilot.data import TICKETS
from copilot.pipeline import resolve, validate
from copilot.redact import redact
from copilot.retrieve import MODES, index

GATE = {"mrr": 0.90, "abstain_recall": 0.75, "false_abstain": 0.15, "redaction_recall": 1.0, "validator": 1.0}

PII = [("Call me on 415-555-0142 about it", "415-555-0142"), ("mail jo.doe@plant.example please", "jo.doe@plant.example"),
       ("account 99887766 is affected", "99887766"), ("Hello, this is Priya Raman from the plant", "Priya Raman"),
       ("phone +44 20 7946 0958", "7946 0958"), ("Acct #12345678 billing", "12345678")]
VALIDATOR = [
    ("Wash the coil [C-101] and keep pressure under 380 psi.", ["C-101"], True),
    ("Wash the coil [C-999].", ["C-101"], False),
    ("Wash the coil and restart.", ["C-101"], False),
    ("Keep pressure under 500 psi [C-101].", ["C-101"], False),
    ("Replace the sensor [C-106].", ["C-101", "C-106"], True),
]


def retrieval(mode: str) -> dict:
    ranks = []
    for _id, product, text, want in TICKETS:
        if want is None:
            continue
        ids = [h["id"] for h in index().search(text, product, mode, k=len(index().cases))]
        ranks.append(ids.index(want) + 1)
    n = len(ranks)
    return {"n": n, "hit@1": round(sum(r == 1 for r in ranks) / n, 3), "hit@3": round(sum(r <= 3 for r in ranks) / n, 3),
            "mrr": round(math.fsum(1 / r for r in ranks) / n, 3)}


def abstention() -> dict:
    tp = fn = fa = ans = 0
    misses = []
    for tid, product, text, want in TICKETS:
        d = resolve(text, product, use_model=False)["decision"]
        if want is None:
            if d == "answer":
                fn += 1
                misses.append(tid)
            else:
                tp += 1
        else:
            ans += 1
            if d != "answer":
                fa += 1
                misses.append(tid)
    return {"abstain_recall": round(tp / (tp + fn), 3), "false_abstain": round(fa / ans, 3),
            "unanswerable": tp + fn, "answerable": ans, "wrong": misses}


def redaction() -> dict:
    ok = sum(secret not in redact(text)[0] for text, secret in PII)
    return {"redaction_recall": round(ok / len(PII), 3), "n": len(PII)}


def validator() -> dict:
    ok = sum(validate(r, a, "")[0] == want for r, a, want in VALIDATOR)
    return {"validator": round(ok / len(VALIDATOR), 3), "n": len(VALIDATOR)}


def evaluate() -> dict:
    modes = {m: retrieval(m) for m in MODES}
    a, r, v = abstention(), redaction(), validator()
    got = {"mrr": modes["hybrid+rerank"]["mrr"], **{k: a[k] for k in ("abstain_recall", "false_abstain")},
           "redaction_recall": r["redaction_recall"], "validator": v["validator"]}
    gate = {k: (got[k] <= GATE[k] if k == "false_abstain" else got[k] >= GATE[k]) for k in GATE}
    return {"retrieval": modes, "abstention": a, "redaction": r, "validator": v, "gate": GATE, "got": got,
            "pass": all(gate.values()), "gate_detail": gate}


if __name__ == "__main__":
    r = evaluate()
    for m, x in r["retrieval"].items():
        print(f"{m:15} n={x['n']} hit@1={x['hit@1']} hit@3={x['hit@3']} mrr={x['mrr']}")
    print("abstention", r["abstention"])
    print("redaction", r["redaction"], "validator", r["validator"])
    print("gate", r["gate_detail"], "PASS" if r["pass"] else "FAIL")
    sys.exit(0 if r["pass"] else 1)
