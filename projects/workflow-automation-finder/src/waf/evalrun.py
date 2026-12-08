"""Offline eval on the synthetic customers: python -m waf.evalrun [--gate].

Three layers: candidate ranking against a 'most hours' baseline, fault diagnosis on injected
faults (every fault is applied to a copy of the recorded deliveries and re-signed, so the
diagnoser is scored on cases it did not construct), and risk retrieval against hand-labelled
notes."""

import copy
import json
import sys

from waf import integration, mining, notes
from waf.data import CUSTOMERS, samples, sign

FAULTS = ("signature_header_changed", "signature_invalid", "field_renamed",
          "type_changed", "field_missing")
EXPECTED_TOP = {"northbound": "Key delivery confirmation into billing",
                "larkspur": "Copy settled payment into ledger",
                "ridgeback": "Page on-call for escalated ticket"}
TYPE_FAULT = {"northbound": str, "larkspur": lambda v: round(float(v) * 100)}
GATE = {"top_candidate": 1.0, "diagnosis": 0.9, "repair": 0.8, "risk_f1": 0.8}


def _pop(body: dict, path: str):
    *parents, last = path.split(".")
    for p in parents:
        body = body[p]
    return body, last


def inject(cid: str, config: dict, fault: str) -> list[dict]:
    c = CUSTOMERS[cid]
    env = c["environment"]
    if fault == "type_changed" and cid not in TYPE_FAULT:
        return []
    target = "amount_cents" if "amount_cents" in config["mapping"] else next(iter(config["mapping"]))
    path = config["mapping"][target]["from"]
    out = []
    for s in samples(cid):
        if s["era"] != "spec":
            continue
        s = copy.deepcopy(s)
        body = s["body"]
        holder, last = _pop(body, path)
        if fault == "field_renamed":
            holder[last + "_v2"] = holder.pop(last)
        elif fault == "type_changed":
            holder[last] = TYPE_FAULT[cid](holder[last])
        elif fault == "field_missing":
            del holder[last]
        if fault != "signature_invalid":
            s["headers"][env["sig_header"]] = env["sig_prefix"] + sign(c["secret"], body)
        else:
            s["headers"][env["sig_header"]] = "0" * 64
        if fault == "signature_header_changed":
            s["headers"][env["sig_header"] + "-256"] = s["headers"].pop(env["sig_header"])
        out.append(s)
    return out


def eval_candidates() -> dict:
    ours = sum(mining.candidates(c)[0]["step"] == EXPECTED_TOP[c] for c in CUSTOMERS)
    naive = sum(mining.naive_top(c) == EXPECTED_TOP[c] for c in CUSTOMERS)
    n = len(CUSTOMERS)
    return {"customers": n, "ours": ours / n, "most_hours_baseline": naive / n}


def eval_diagnosis() -> dict:
    per_class: dict[str, dict] = {}
    for fault in ("none", *FAULTS):
        hit = repaired = total = 0
        for cid in CUSTOMERS:
            config = integration.synthesise(cid)
            if fault == "none":
                replaced = [s for s in samples(cid) if s["era"] == "spec"]
            else:
                replaced = inject(cid, config, fault)
            if not replaced:
                continue
            res = integration.diagnose(cid, config, replaced)
            total += 1
            want = "none" if fault == "none" else fault
            hit += res["cause"] == want
            repaired += res["fixed"] if fault != "none" else 1
        per_class[fault] = {"cases": total, "cause_correct": round(hit / total, 2),
                            "repaired": round(repaired / total, 2)}
    real = "ridgeback"
    config = integration.synthesise(real)
    res = integration.diagnose(real, config)
    per_class["field_renamed_captured"] = {
        "cases": 1, "cause_correct": float(res["cause"] == "field_renamed"),
        "repaired": float(res["fixed"])}
    return per_class


def eval_risks() -> dict:
    tp = fp = fn = 0
    for cid, c in CUSTOMERS.items():
        found = {(s["id"], r["category"]) for r in notes.risks(cid) for s in r["sources"]}
        truth = {(nid, cat) for nid, cats in c["labels"].items() for cat in cats}
        tp += len(found & truth)
        fp += len(found - truth)
        fn += len(truth - found)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": round(p, 2), "recall": round(r, 2),
            "f1": round(2 * p * r / (p + r), 2) if p + r else 0.0}


def run() -> dict:
    cand, diag, risk = eval_candidates(), eval_diagnosis(), eval_risks()
    faults = [v for k, v in diag.items() if k != "none"]
    fixable = ("field_renamed", "type_changed", "signature_header_changed",
               "field_renamed_captured")
    summary = {
        "top_candidate": cand["ours"],
        "diagnosis": round(sum(v["cause_correct"] for v in faults) / len(faults), 2),
        "repair": round(sum(diag[k]["repaired"] for k in fixable) / len(fixable), 2),
        "risk_f1": risk["f1"]}
    return {"candidates": cand, "diagnosis": diag, "risks": risk, "summary": summary,
            "gate": GATE, "passed": all(summary[k] >= v for k, v in GATE.items())}


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, indent=2))
    sys.exit(0 if "--gate" not in sys.argv or result["passed"] else 1)
