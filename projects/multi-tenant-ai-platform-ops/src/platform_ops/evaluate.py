"""Offline eval: root-cause accuracy over seeded incidents, per class. Reproduces to the digit
(no model involved) and exits non-zero below the gate."""

from __future__ import annotations

import sys
from pathlib import Path

from . import agent, evidence
from .telemetry import SCENARIOS, build

GOLD = {"bad-deploy": "bad_deploy", "saturation": "capacity_saturation",
        "dependency-failure": "dependency_failure", "noisy-alert": "noisy_alert",
        "config-drift": "config_drift", "false-alarm": "false_alarm"}
SEEDS = range(8)
GATE = 0.80


def run() -> dict:
    per, cases = {}, []
    for sc in SCENARIOS:
        ok = 0
        for seed in SEEDS:
            inc = build(sc, seed)
            res = agent.investigate(inc)
            hit = res["root_cause"] == GOLD[sc]
            abst = res["root_cause"] == "inconclusive"
            resolves = all(evidence.resolve(inc, e) for e in res["evidence"]) and bool(
                res["evidence"] or res["root_cause"] == "inconclusive")
            gated = (res["action"] is None) == (sc == "false-alarm")
            ok += hit
            cases.append({"scenario": sc, "seed": seed, "gold": GOLD[sc], "got": res["root_cause"],
                          "correct": hit, "abstained": abst, "wrong": not hit and not abst, "evidence_resolves": resolves, "action_ok": gated,
                          "hard": seed >= 3})
        per[sc] = {"correct": ok, "total": len(SEEDS), "accuracy": round(ok / len(SEEDS), 3)}
    n = len(cases)
    hard = [c for c in cases if c["hard"]]
    out = {
        "accuracy": round(sum(c["correct"] for c in cases) / n, 3),
        "abstained": sum(c["abstained"] for c in cases),
        "confidently_wrong": sum(c["wrong"] for c in cases),
        "hard_variant_accuracy": round(sum(c["correct"] for c in hard) / len(hard), 3),
        "evidence_resolves": round(sum(c["evidence_resolves"] for c in cases) / n, 3),
        "action_policy_ok": round(sum(c["action_ok"] for c in cases) / n, 3),
        "cases": n, "per_class": per, "gate": GATE,
        "misses": [c for c in cases if not c["correct"]],
        "note": "Synthetic incidents from the same generator the agent is tested on; seeds 3-5 drop "
                "half the decisive log lines and seeds 6-7 drop all of them. This shows the logic is consistent, not "
                "that it would hold on real production telemetry.",
    }
    out["passed"] = (out["accuracy"] >= GATE and out["evidence_resolves"] == 1.0
                     and out["confidently_wrong"] == 0)
    return out


def report(r: dict) -> str:
    lines = ["# Eval report", "", f"Cases: {r['cases']} (6 incident classes x 8 seeds)", "",
             "| class | correct | accuracy |", "|---|---|---|"]
    for k, v in r["per_class"].items():
        lines.append(f"| {k} | {v['correct']}/{v['total']} | {v['accuracy']:.3f} |")
    lines += ["", f"- overall accuracy: {r['accuracy']:.3f} (gate {r['gate']})",
              f"- abstained (inconclusive, handed to a human): {r['abstained']}; "
              f"confidently wrong: {r['confidently_wrong']} (gate: 0)",
              f"- hard variants (decisive evidence partly dropped): {r['hard_variant_accuracy']:.3f}",
              f"- every cited evidence id resolves: {r['evidence_resolves']:.3f}",
              f"- false alarm yields no action, others yield one: {r['action_policy_ok']:.3f}",
              "", r["note"]]
    for m in r["misses"]:
        lines.append(f"- miss: {m['scenario']} seed {m['seed']} got {m['got']}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    res = run()
    text = report(res)
    print(text)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    sys.exit(0 if res["passed"] else 1)
