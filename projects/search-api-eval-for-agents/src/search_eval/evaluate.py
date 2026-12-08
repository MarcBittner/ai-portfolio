"""Offline eval: backend scores per prospect, diagnosis by fault injection, grounding checks. Reproducible to the digit."""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import date, timedelta
from typing import Any

from .agent import check_answer
from .backends import search
from .data import AS_OF, BACKENDS, PROSPECTS
from .diagnose import diagnose
from .metrics import benchmark, extractive_answer, mean
from .poc import clean_config, validate

FAULTS = ["domain_typo", "domain_missing", "date_window", "num_results", "backend_weak"]


def _inject(fault: str, cfg: dict[str, Any]) -> dict[str, Any] | None:
    c = copy.deepcopy(cfg)
    dom = c["include_domains"]
    if fault == "domain_typo":
        if not dom:
            return None
        dom[-1] = dom[-1][:-1]
    elif fault == "domain_missing":
        if len(dom) < 2:
            return None
        dom.pop(0 if "docs" in dom[0] or "ledger" in dom[0] else -1)
    elif fault == "date_window":
        c["start_published_date"] = (date.fromisoformat(AS_OF) - timedelta(days=20)).isoformat()
    elif fault == "num_results":
        c["num_results"] = 1
    elif fault == "backend_weak":
        c["backend"] = "serp_proxy"
    return c


def diagnosis_eval() -> dict[str, Any]:
    per: dict[str, dict[str, int]] = {f: {"cases": 0, "failing": 0, "correct": 0, "harmless": 0} for f in FAULTS}
    wrong: list[dict[str, str]] = []
    clean_ok = 0
    for pid, p in PROSPECTS.items():
        base = clean_config(pid)
        clean_ok += validate(p, base)["ready"]
        for f in FAULTS:
            cfg = _inject(f, base)
            if cfg is None:
                continue
            row = per[f]
            row["cases"] += 1
            val = validate(p, cfg)
            d = diagnose(p, cfg)
            if val["ready"]:
                row["harmless"] += 1
                if d["cause"] != "healthy":
                    wrong.append({"case": f"{pid}/{f}", "got": d["cause"], "truth": "healthy"})
                continue
            row["failing"] += 1
            if d["cause"] == f:
                row["correct"] += 1
            else:
                wrong.append({"case": f"{pid}/{f}", "got": d["cause"], "truth": f})
    failing = sum(r["failing"] for r in per.values())
    correct = sum(r["correct"] for r in per.values())
    return {"per_fault": per, "clean_configs_ready": f"{clean_ok}/{len(PROSPECTS)}", "wrong": wrong,
            "accuracy": round(correct / failing, 3) if failing else 0.0, "failing_cases": failing}


GROUND_CASES = [
    ("Calls POST /v3/deliveries/{id}/replay to resend it [1].", True),
    ("The limit is 600 requests per minute [1].", True),
    ("The limit is 900 requests per minute [1].", False),
    ("Use the replay endpoint [4].", False),
    ("Use the replay endpoint.", False),
    ("Replays are signed with the current secret [1] and expire after 30 days [1].", False),
]


def grounding_eval() -> dict[str, Any]:
    sources = [{"text": "To resend an event, call POST /v3/deliveries/{id}/replay. The API allows 600 requests per "
                        "minute. Replays are signed with the current secret."}]
    rows = []
    for text, expect in GROUND_CASES:
        ok, why = check_answer(text, sources)
        rows.append({"text": text, "accepted": ok, "expected": expect, "ok": ok == expect, "why": why})
    cited = bad = 0
    for p in PROSPECTS.values():
        for q in p["questions"]:
            hits = search("hybrid_fresh", q["text"], {"num_results": 3})
            ids = {h["id"] for h in hits}
            for a in extractive_answer(q["text"], hits):
                cited += 1
                bad += a["id"] not in ids
    return {"crafted": rows, "crafted_correct": sum(r["ok"] for r in rows), "crafted_total": len(rows),
            "extractive_citations": cited, "extractive_invalid": bad}


def backend_eval() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for pid in PROSPECTS:
        b = benchmark(pid)
        out[pid] = {"winner": b["winner"], "expected": PROSPECTS[pid]["expected_winners"],
                    "rows": {r["backend"]: {k: r[k] for k in ("ndcg", "recall", "fresh", "answer", "p95_ms", "monthly_cost", "score")}
                             for r in b["rows"]}}
    overall = {}
    for bk in BACKENDS:
        overall[bk] = {m: round(mean([out[pid]["rows"][bk][m] for pid in out if out[pid]["rows"][bk][m] is not None]), 3)
                       for m in ("ndcg", "recall", "answer")}
    return {"per_prospect": out, "overall": overall}


def run() -> dict[str, Any]:
    be, dg, gr = backend_eval(), diagnosis_eval(), grounding_eval()
    scout = be["per_prospect"]["scout"]["rows"]
    checks = {
        "winners as labelled": all(v["winner"] in v["expected"] for v in be["per_prospect"].values()),
        "freshness-bound prospect: freshness-aware backend beats the incumbent-style one by 0.2 nDCG":
            scout["hybrid_fresh"]["ndcg"] - scout["serp_proxy"]["ndcg"] >= 0.2,
        "diagnosis accuracy at least 0.9 on failing injections": dg["accuracy"] >= 0.9,
        "all clean configurations are ready": dg["clean_configs_ready"] == f"{len(PROSPECTS)}/{len(PROSPECTS)}",
        "grounding check right on every crafted answer": gr["crafted_correct"] == gr["crafted_total"],
        "extractive citations all retrieved": gr["extractive_invalid"] == 0,
    }
    digest = hashlib.sha256(json.dumps([be, dg, gr], sort_keys=True).encode()).hexdigest()[:12]
    return {"backends": be, "diagnosis": dg, "grounding": gr, "gate": checks, "gate_pass": all(checks.values()),
            "digest": digest,
            "note": "Backends are deterministic simulations; latency and cost are declared profiles, not measurements."}


if __name__ == "__main__":
    r = run()
    print(json.dumps({k: r[k] for k in ("gate", "gate_pass", "digest")}, indent=1))
    print(json.dumps(r["diagnosis"], indent=1))
    raise SystemExit(0 if r["gate_pass"] else 1)
