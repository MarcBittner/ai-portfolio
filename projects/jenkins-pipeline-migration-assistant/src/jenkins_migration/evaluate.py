"""Labelled cases scored per class. Runs offline; this is the regression gate."""

from jenkins_migration import diff, fleet, harness, jenkins, samples

GATE = {"item_precision": 1.0, "item_recall": 1.0, "fleet_manual_recall": 1.0, "fleet_manual_precision": 1.0, "lost_behaviours": 0}


def _score(pairs: list[tuple[set, set]]) -> tuple[dict, float, float]:
    classes: dict[str, dict] = {}
    for exp, got in pairs:
        for c in exp | got:
            m = classes.setdefault(c, {"tp": 0, "fp": 0, "fn": 0})
            m["tp"] += c in exp and c in got
            m["fp"] += c in got and c not in exp
            m["fn"] += c in exp and c not in got
    per = {c: {**m, "precision": round(m["tp"] / (m["tp"] + m["fp"]), 3) if m["tp"] + m["fp"] else 1.0, "recall": round(m["tp"] / (m["tp"] + m["fn"]), 3) if m["tp"] + m["fn"] else 1.0}
           for c, m in sorted(classes.items())}
    tp, fp, fn = (sum(m[k] for m in classes.values()) for k in ("tp", "fp", "fn"))
    return per, (tp / (tp + fp) if tp + fp else 1.0), (tp / (tp + fn) if tp + fn else 1.0)


def run() -> dict:
    cases, pairs, lost = [], [], 0
    for sid, s in samples.SAMPLES.items():
        r = diff.run(s["text"])
        got = {m["id"] for m in r["manual"]} | {f["id"] for f in r["findings"]}
        exp = set(s["expect"])
        pairs.append((exp, got))
        lost += r["counts"]["lost"]
        cases.append({"case": sid, "expected": sorted(exp), "got": sorted(got), "lost": r["counts"]["lost"], "ok": exp == got and r["counts"]["lost"] == 0})
    per, p, rc = _score(pairs)
    fp_pairs = []
    for job in fleet.jobs():
        j = jenkins.parse(job["text"])
        d = diff.compare(j, harness.convert(j, job["name"], False))
        lost += d["counts"]["lost"]
        fp_pairs.append(({MANUAL for f, MANUAL in fleet.MANUAL_FEATURES.items() if f in job["features"]}, {m["id"] for m in d["manual"]}))
    fper, fp_, fr = _score(fp_pairs)
    summary = {"item_precision": round(p, 3), "item_recall": round(rc, 3), "fleet_manual_precision": round(fp_, 3), "fleet_manual_recall": round(fr, 3), "lost_behaviours": lost}
    ok = all(summary[k] >= v for k, v in GATE.items() if k != "lost_behaviours") and lost == 0
    return {"cases": cases, "classes": per, "fleet_classes": fper, "summary": summary, "gate": GATE, "passed": ok,
            "note": "Four hand-labelled Jenkinsfiles (expected manual items and security findings) plus 120 generated ones whose manual items are known from how they were built. "
            "The generated ones were written with the converter's own supported constructs in mind, so they guard regressions; they do not prove coverage of a real fleet. "
            "lost_behaviours counts behaviours present in the Jenkinsfile and absent from the YAML across all 124 conversions."}
