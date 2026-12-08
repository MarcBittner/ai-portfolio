"""Offline, reproducible checks with a pass/fail gate. Run: python -m ikeval.evaluate"""
from __future__ import annotations

import copy
import json
from typing import Any

from .build import build, sections_of, validate_item
from .data import CUSTOMERS
from .score import everything

MIN_V3 = 0.85


def _mutations(c: dict, built: dict) -> list[tuple[str, dict]]:
    base = next(i for i in built["items"] if i["gating"] and i["answerable"] and i["origin"] == "generated")
    out = []
    m = copy.deepcopy(base); m["answer"] = "999 years"; out.append(("answer not in quote", m))
    m = copy.deepcopy(base); m["quote"] = base["quote"] + " Invented extra sentence."; out.append(("quote altered", m))
    m = copy.deepcopy(base); m["sources"] = ["NOPE.1"]; out.append(("missing section", m))
    sup = [s for s in sections_of(c["docs"]) if s["status"] != "current"]
    if sup:
        m = copy.deepcopy(base); m["sources"] = [sup[0]["id"]]; m["quote"] = sup[0]["text"].split(". ")[0]
        m["answer"] = m["quote"]; out.append(("cites superseded revision", m))
    return out


def run() -> dict[str, Any]:
    data = everything()
    per = data["per_customer"]
    checks: dict[str, Any] = {}
    ungrounded = [i["id"] for cid, p in per.items() for i in p["built"]["items"]
                  if i["gating"] and i["answerable"] and validate_item(i, CUSTOMERS[cid]["docs"])]
    checks["ungrounded_gating_items"] = ungrounded
    false_gate = []
    for cid, c in CUSTOMERS.items():
        for name, m in _mutations(c, build(c)):
            if not validate_item(m, c["docs"]):
                false_gate.append(f"{cid}: {name}")
    checks["mutations_wrongly_accepted"] = false_gate
    conflict_counts = {cid: len(p["built"]["conflicts"]) for cid, p in per.items()}
    checks["conflicts_found"] = conflict_counts
    acc = {wf: round(t["accuracy"], 3) for wf, t in data["total"].items()}
    v3_by_customer = {cid: round(p["scores"]["v3"]["accuracy"], 3) for cid, p in per.items()}
    regress = {cid: p["regressions"] for cid, p in per.items() if p["regressions"]}
    stale_v3 = sum(p["scores"]["v3"]["stale"] for p in per.values())
    gate = {
        "all_items_grounded": not ungrounded,
        "no_bad_item_accepted": not false_gate,
        "conflict_only_where_planted": conflict_counts == {"harbor": 0, "county": 0, "labs": 1},
        "iterations_improve": acc["v1"] < acc["v2"] < acc["v3"],
        f"v3_at_least_{MIN_V3}_each_customer": all(a >= MIN_V3 for a in v3_by_customer.values()),
        "no_item_regresses_v2_to_v3": not regress,
        "v3_never_cites_superseded": stale_v3 == 0,
    }
    return {"gate_pass": all(gate.values()), "gate": gate, "accuracy": acc, "v3_by_customer": v3_by_customer,
            "per_kind_v3": data["total"]["v3"]["by_kind"], "checks": checks, "regressions": regress,
            "known_misses_v3": [{"customer": cid, "id": f["id"], "cause": f["cause"], "detail": f["detail"]}
                                for cid, p in per.items() for f in p["diagnosis"]["v3"]["failures"]],
            "note": "Corpora and rules were written together; this is a regression guard for the pipeline, not a benchmark of a model."}


if __name__ == "__main__":
    r = run()
    print(json.dumps(r, indent=2))
    raise SystemExit(0 if r["gate_pass"] else 1)
