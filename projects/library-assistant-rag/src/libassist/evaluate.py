"""Offline eval: deterministic, no model. `python -m libassist.evaluate`."""

import hashlib
import json
import re
import sys

from libassist import calc, engine, verify
from libassist.kb import cases, doc_by_id
from libassist.text import norm_number, numbers

CLASSES = ("answer", "escalate", "refuse")
GATE = {"disposition_accuracy": 0.9, "answer_hit_at_1": 0.85, "drift_detected": 1.0,
        "false_alarms": 0.0}


def _split(case_id: str) -> str:
    return "holdout" if case_id.startswith("h") else "dev"


def _corrupt(text: str) -> tuple[str, str]:
    nums = re.findall(r"\d+(?:\.\d+)?", re.sub(r"\[d\d+\]", "", text))
    if nums:
        n = nums[0]
        return text.replace(n, "999", 1), "number"
    return text + " See [d99].", "citation"


def run() -> dict:
    rows, drift = [], []
    for c in cases():
        r = engine.ask(c.question)
        pred = r["disposition"]
        row = {"id": c.id, "split": _split(c.id), "klass": c.klass, "pred": pred,
               "ok": pred == c.klass, "model_called": r["model_called"]}
        if c.klass == "answer":
            top = r["hits"][0]["id"] if r["hits"] else None
            row["hit1"] = top in c.gold
            row["facts_ok"] = all(norm_number(f) in numbers(r["answer"]) or f in r["answer"]
                                  for f in c.facts)
            row["cited_ok"] = bool(r["answer"]) and f"[{top}]" in r["answer"]
            ids = [h["id"] for h in r["hits"]]
            allowed = " ".join(doc_by_id(i).text for i in ids)
            if r["computed"]:
                allowed += " " + calc.describe(r["computed"])
            clean = verify.check(r["answer"], ids, allowed, c.question)
            bad_text, kind = _corrupt(r["answer"])
            caught = verify.check(bad_text, ids, allowed, c.question)
            drift.append({"id": c.id, "pass": clean["passed"], "kind": kind,
                          "false_alarm": not clean["passed"] or bool(clean["dropped"]),
                          "caught": not caught["passed"] or bool(caught["dropped"])})
        rows.append(row)

    def acc(sel):
        sel = list(sel)
        return round(sum(x["ok"] for x in sel) / len(sel), 3) if sel else None

    per_class = {k: {"n": sum(r["klass"] == k for r in rows),
                     "accuracy": acc(r for r in rows if r["klass"] == k)} for k in CLASSES}
    ans = [r for r in rows if r["klass"] == "answer"]
    metrics = {
        "disposition_accuracy": acc(rows),
        "answer_hit_at_1": round(sum(r["hit1"] for r in ans) / len(ans), 3),
        "answer_facts_ok": round(sum(r["facts_ok"] for r in ans) / len(ans), 3),
        "refusals_before_model": round(sum(not r["model_called"] for r in rows
                                           if r["klass"] == "refuse") /
                                       sum(r["klass"] == "refuse" for r in rows), 3),
        "drift_detected": round(sum(d["caught"] for d in drift) / len(drift), 3),
        "false_alarms": round(sum(d["false_alarm"] for d in drift) / len(drift), 3),
    }
    def hit(s):
        a = [r for r in ans if r["split"] == s]
        return round(sum(r["hit1"] for r in a) / len(a), 3)

    splits = {s: {"n": sum(r["split"] == s for r in rows),
                  "accuracy": acc(r for r in rows if r["split"] == s),
                  "answer_hit_at_1": hit(s)}
              for s in ("dev", "holdout")}
    gate = {k: (metrics[k] >= v if k != "false_alarms" else metrics[k] <= v)
            for k, v in GATE.items()}
    body = {"per_class": per_class, "metrics": metrics, "splits": splits,
            "gate": gate, "gate_passed": all(gate.values()),
            "misses": [r["id"] for r in rows if not r["ok"] or
                       (r["klass"] == "answer" and not r["hit1"])],
            "drift": {"n": len(drift), "number": sum(d["kind"] == "number" for d in drift),
                      "citation": sum(d["kind"] == "citation" for d in drift)}}
    body["digest"] = hashlib.sha256(
        json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    body["rows"] = rows
    return body


def main() -> int:
    res = run()
    print(f"{'class':10} {'n':>3} {'accuracy':>9}")
    for k, v in res["per_class"].items():
        print(f"{k:10} {v['n']:>3} {v['accuracy']:>9}")
    for k, v in res["metrics"].items():
        print(f"{k:24} {v}")
    print("splits", res["splits"], "misses", res["misses"])
    print("gate", "PASS" if res["gate_passed"] else "FAIL", "digest", res["digest"])
    return 0 if res["gate_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
