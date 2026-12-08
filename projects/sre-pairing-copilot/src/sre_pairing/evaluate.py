"""Labelled cases scored per class. Runs offline; this is the regression gate."""

from sre_pairing import iac, incident, jvm, scenarios

GATE = {"incident_accuracy": 1.0, "finding_precision": 1.0, "finding_recall": 1.0}


def run() -> dict:
    inc = []
    for sid, sc in scenarios.SCENARIOS.items():
        r = incident.analyse(sid)
        t = sc["truth"]
        def label(cat, svc):
            return cat + (" @ " + svc if svc else "")

        inc.append({"case": sid, "expected": label(t["category"], t["first_service"]), "got": label(r["category"], r["first_service"]),
                    "ok": r["incident"] == t["incident"] and r["category"] == t["category"] and r["first_service"] == t["first_service"]})
    cases = [("jvm", k, v["expect"], sorted(x["id"] for x in jvm.analyse(v["text"])["findings"])) for k, v in jvm.SAMPLES.items()]
    cases += [("iac", k, v["expect"], sorted(x["id"] for x in iac.review(v["text"])["findings"])) for k, v in iac.SAMPLES.items()]
    classes: dict[str, dict] = {}
    for _, _, exp, got in cases:
        for c in set(exp) | set(got):
            m = classes.setdefault(c, {"tp": 0, "fp": 0, "fn": 0})
            m["tp"] += c in exp and c in got
            m["fp"] += c in got and c not in exp
            m["fn"] += c in exp and c not in got
    per = {c: {**m, "precision": round(m["tp"] / (m["tp"] + m["fp"]), 3) if m["tp"] + m["fp"] else 1.0, "recall": round(m["tp"] / (m["tp"] + m["fn"]), 3) if m["tp"] + m["fn"] else 1.0}
           for c, m in sorted(classes.items())}
    tp, fp, fn = (sum(m[k] for m in classes.values()) for k in ("tp", "fp", "fn"))
    summary = {"incident_accuracy": round(sum(x["ok"] for x in inc) / len(inc), 3), "finding_precision": round(tp / (tp + fp), 3), "finding_recall": round(tp / (tp + fn), 3)}
    return {"incidents": inc, "findings_by_class": per, "cases": [{"area": a, "case": c, "expected": e, "got": g, "ok": e == g} for a, c, e, g in cases], "summary": summary,
            "gate": GATE, "passed": all(summary[k] >= v for k, v in GATE.items()),
            "note": "Synthetic cases written to cover each rule once, including three that must stay quiet (a healthy service, a scanner, a clean diff). Small by design: it guards the rules, "
            "it does not prove coverage."}
