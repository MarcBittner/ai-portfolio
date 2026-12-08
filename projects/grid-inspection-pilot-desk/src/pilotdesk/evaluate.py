"""One command, four checks, a regression gate. Run: python -m pilotdesk.evaluate [--write]."""

from __future__ import annotations

import math
import sys
from pathlib import Path

from pilotdesk import facts, quality, validate, workorders
from pilotdesk.data import DATASETS, generate

SEEDS = range(8)
QUESTIONS = [
    ("dev", "Does our imagery leave our network?", "F1"), ("dev", "How do you encrypt data?", "F3"),
    ("dev", "Can someone tamper with the webhook payload?", "F4"),
    ("dev", "Are you SOC 2 certified?", "F16"), ("dev", "How long do you keep our data?", "F10"),
    ("dev", "Do you train on our photos with a third-party LLM?", "F15"),
    ("dev", "Can you integrate with our SCADA system?", "F17"), ("dev", "Do you support thermal cameras?", "F14"),
    ("dev", "How accurate is it?", "F12"), ("dev", "Could it create a work order twice?", "F6"),
    ("dev", "Does it log in with Okta?", "F8"), ("dev", "Which cloud region is it hosted in?", "F9"),
    ("dev", "What is your pricing?", None), ("dev", "Who sits on your board?", None),
    ("dev", "Will you forecast storm damage?", None), ("dev", "Where are your offices?", None),
    ("held-out", "Are the photos copied into your cloud account?", "F1"),
    ("held-out", "Is the data encrypted when it is stored?", "F3"),
    ("held-out", "What stops a callback from being forged?", "F4"),
    ("held-out", "Does a person approve work orders before they are sent?", "F5"),
    ("held-out", "What if our work order system is unavailable for an hour?", "F7"),
    ("held-out", "How many images can it score per hour?", "F11"),
    ("held-out", "Which error rate do you guarantee?", "F12"),
    ("held-out", "Do the models see our pictures of the towers?", "F15"),
    ("held-out", "Can it switch a breaker or touch the control room?", "F17"),
    ("held-out", "How many staff does the company have?", None),
    ("held-out", "Which drone should we buy?", None),
    ("held-out", "Can you promise delivery in two weeks?", None),
]
GATES = {"answer_hit": 0.85, "abstain_correct": 0.85, "quality_exact": 1.0, "drift_recall": 0.9,
         "delivery_checks": 1.0, "pilot_precision": 0.85}


def eval_qa() -> dict:
    out = {}
    for split in ("dev", "held-out"):
        ans = [(q, e) for s, q, e in QUESTIONS if s == split and e]
        non = [q for s, q, e in QUESTIONS if s == split and not e]
        hit = sum(e in facts.retrieve(q)["ids"] for q, e in ans)
        ok = sum(not facts.retrieve(q)["answerable"] for q in non)
        out[split] = {"answerable": len(ans), "hit": hit, "out_of_scope": len(non), "abstained": ok}
    tot = {k: sum(v[k] for v in out.values()) for k in ("answerable", "hit", "out_of_scope", "abstained")}
    misses = [q for _, q, e in QUESTIONS if (e and e not in facts.retrieve(q)["ids"]) or (not e and facts.retrieve(q)["answerable"])]
    return {"misses": misses, "splits": out, "answer_hit": tot["hit"] / tot["answerable"],
            "abstain_correct": tot["abstained"] / tot["out_of_scope"], **{f"n_{k}": v for k, v in tot.items()}}


def eval_quality() -> dict:
    tally = {k: [0, 0, 0] for k in ("messy", "unknown", "dup", "no_time", "drift")}
    for name in DATASETS:
        for s in SEEDS:
            ds = generate(name, s)
            r = quality.report(ds)
            found = {"messy": r["matched_after_fix"] - r["exact_match"], "unknown": r["unmatched"],
                     "dup": r["duplicate_rows"], "no_time": r["missing_timestamp"], "drift": r["gps_review"]}
            for k, v in found.items():
                inj = ds["injected"][k]
                tally[k][0] += min(v, inj)
                tally[k][1] += v
                tally[k][2] += inj
    res = {k: {"found": f, "reported": rep, "injected": inj,
               "precision": f / rep if rep else 1.0, "recall": f / inj if inj else 1.0}
           for k, (f, rep, inj) in tally.items()}
    exact = min(min(v["precision"], v["recall"]) for k, v in res.items() if k != "drift")
    return {"issues": res, "quality_exact": exact, "drift_recall": res["drift"]["recall"]}


def eval_delivery() -> dict:
    checks, passed = 0, 0
    for name in DATASETS:
        for s in SEEDS:
            ds = generate(name, s)
            cleaned = quality.clean(ds)
            orders = workorders.propose(cleaned, 0.5)["orders"][:12]
            approved = [o["id"] for o in orders[::2]]
            first = {orders[0]["idempotency_key"]}
            sys_ = workorders.SimulatedAssetSystem(fail_once=first)
            r1 = workorders.deliver(orders, approved, sys_)
            r2 = workorders.deliver(orders, approved, sys_)
            tam = workorders.deliver(orders[:1], [orders[0]["id"]], workorders.SimulatedAssetSystem(), tamper=True)
            for ok in (len(sys_.created) == len(approved),
                       all(x["status"] == "not sent" for x in r1 if x["order"] not in approved),
                       all(x["status"] == "duplicate suppressed" for x in r2 if x["order"] in approved),
                       tam[0]["status"].startswith("rejected")):
                checks += 1
                passed += ok
    return {"checks": checks, "passed": passed, "delivery_checks": passed / checks}


def eval_pilot() -> dict:
    rows, met = [], 0
    for name in DATASETS:
        for s in SEEDS:
            ds = generate(name, s)
            cleaned = quality.clean(ds)
            pick = validate.pick(validate.sweep(cleaned, ds["truth"]), 0.8)
            met += (pick["precision"] or 0) >= 0.8
            rows.append((name, pick))
    per = {}
    for name in DATASETS:
        sel = [p for n, p in rows if n == name]
        per[name] = {"threshold": math.fsum(p["threshold"] for p in sel) / len(sel),
                     "precision": math.fsum(p["precision"] for p in sel) / len(sel),
                     "recall": math.fsum(p["recall"] for p in sel) / len(sel)}
    return {"per_dataset": per, "pilot_precision": met / len(rows)}


def evaluate() -> dict:
    rep = {"qa": eval_qa(), "quality": eval_quality(), "delivery": eval_delivery(), "pilot": eval_pilot()}
    got = {"answer_hit": rep["qa"]["answer_hit"], "abstain_correct": rep["qa"]["abstain_correct"],
           "quality_exact": rep["quality"]["quality_exact"], "drift_recall": rep["quality"]["drift_recall"],
           "delivery_checks": rep["delivery"]["delivery_checks"], "pilot_precision": rep["pilot"]["pilot_precision"]}
    rep["gates"] = {k: {"value": round(got[k], 3), "min": GATES[k], "pass": got[k] >= GATES[k]} for k in GATES}
    rep["pass"] = all(g["pass"] for g in rep["gates"].values())
    return rep


def table(rep: dict) -> str:
    qa, q, d, p = rep["qa"], rep["quality"], rep["delivery"], rep["pilot"]
    L = ["Security Q&A (retrieval over the facts table; the model only phrases the answer)"]
    for s, v in qa["splits"].items():
        L.append(f"  {s:9} answerable {v['hit']}/{v['answerable']} correct fact   out of scope {v['abstained']}/{v['out_of_scope']} declined")
    L += [f"  misses: {m}" for m in qa["misses"]]
    L += ["", "Data-quality checks vs issues injected by the generator (8 seeds x 2 datasets)"]
    for k, v in q["issues"].items():
        L.append(f"  {k:8} injected {v['injected']:4}  reported {v['reported']:4}  precision {v['precision']:.3f}  recall {v['recall']:.3f}")
    L += ["", f"Work-order delivery safety: {d['passed']}/{d['checks']} checks (unapproved never sent, retry after 503, "
          "second send is a duplicate, tampered body rejected)", "",
          "Pilot validation at the chosen threshold (target precision 0.80), mean of 8 samples"]
    for n, v in p["per_dataset"].items():
        L.append(f"  {n:13} threshold {v['threshold']:.2f}  precision {v['precision']:.3f}  recall {v['recall']:.3f}")
    L += ["", "Gates"]
    for k, g in rep["gates"].items():
        L.append(f"  {'PASS' if g['pass'] else 'FAIL'}  {k:16} {g['value']:.3f} (min {g['min']})")
    return "\n".join(L)


if __name__ == "__main__":
    r = evaluate()
    t = table(r)
    print(t)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text("```\n" + t + "\n```\n")
    sys.exit(0 if r["pass"] else 1)
