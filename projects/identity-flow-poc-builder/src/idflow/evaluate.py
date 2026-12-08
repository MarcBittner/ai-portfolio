"""Offline eval: diagnosis, the READY gate and the exchange policy over injected defects."""

from __future__ import annotations

import random

from idflow.agent import generate
from idflow.corpus import DEFECTS, build, inject, sample_ids
from idflow.flow import exchange, factor_ranking, parse_requirements, policy
from idflow.health import apply_fix

_CACHE: dict | None = None


def _property_check(n: int = 2000) -> tuple[int, int]:
    rng = random.Random(7)
    bad = 0
    for _ in range(n):
        c = build(rng.choice(sample_ids()))
        req = parse_requirements(c.notes)
        pol = policy(req, c, factor_ranking(req)[0])
        grants = c.config["agent"]["grants"]
        user = rng.choice(sorted(grants))
        pool = pol["tools"] + ["admin:all"]
        asked = rng.sample(pool, rng.randint(1, len(pool)))
        step = rng.random() < 0.5
        r = exchange(pol, grants, user, asked, step, rng.choice([None, 60, 99999]))
        ok = (set(r["issued"]) <= set(grants[user]) & set(pol["tools"]) & set(asked)
              and (step or not set(r["issued"]) & set(pol["sensitive"]))
              and r["claims"]["expires_in"] <= pol["max_ttl_s"])
        bad += not ok
    return n, bad


def run() -> dict:
    global _CACHE
    if _CACHE:
        return _CACHE
    cases = []
    for cid in sample_ids():
        base = build(cid)
        for defect in DEFECTS:
            c = inject(base, defect)
            r = generate(c)
            found = sorted(f["code"] for f in r["analysis"]["findings"])
            expected = [] if defect == "none" else [defect]
            restored = None
            if defect != "none":
                restored = generate(apply_fix(c, r["plan"]["policy"], defect))["status"]
            cases.append({"customer": cid, "defect": defect, "found": found,
                          "correct": found == expected, "status": r["status"],
                          "after_fix": restored})
    classes = []
    for d in DEFECTS[1:]:
        tp = sum(1 for x in cases if x["defect"] == d and d in x["found"])
        fn = sum(1 for x in cases if x["defect"] == d and d not in x["found"])
        fp = sum(1 for x in cases if x["defect"] != d and d in x["found"])
        classes.append({"class": d, "cases": tp + fn, "recall": round(tp / max(1, tp + fn), 3),
                        "precision": round(tp / max(1, tp + fp), 3), "false_alarms": fp})
    clean = [x for x in cases if x["defect"] == "none"]
    bad = [x for x in cases if x["defect"] != "none"]
    n, violations = _property_check()
    gates = [
        {"gate": "No defective customer is marked READY",
         "pass": all(x["status"] != "READY" for x in bad), "detail": f"{len(bad)} defective cases"},
        {"gate": "Every clean customer reaches READY",
         "pass": all(x["status"] == "READY" for x in clean), "detail": f"{len(clean)} clean cases"},
        {"gate": "Diagnosis exactly matches the injected defect (no extras)",
         "pass": all(x["correct"] for x in cases),
         "detail": f"{sum(x['correct'] for x in cases)}/{len(cases)}"},
        {"gate": "The proposed fix restores READY in every defective case",
         "pass": all(x["after_fix"] == "READY" for x in bad), "detail": f"{len(bad)} fixes applied"},
        {"gate": "Token exchange never issues a scope outside request, grants and manifest, "
                 "never a sensitive one without step-up, never past the lifetime limit",
         "pass": violations == 0, "detail": f"{n} random requests, {violations} violations"},
    ]
    _CACHE = {"cases": cases, "classes": classes, "gates": gates,
              "passed": all(g["pass"] for g in gates),
              "note": "Defects are injected by this repo's own generator, so this measures the "
                      "diagnoser and the READY gate, not how often real pilots have these defects."}
    return _CACHE
