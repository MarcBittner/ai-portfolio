"""Offline eval: findings against hand-labelled requests, fix re-verification, generated-pack checks."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from . import generate, rules
from .data import SAMPLES
from .intake import extract

LABELS = {
    "payout-webhook": {"PR-001", "PR-002", "PR-003", "PR-004", "PR-005", "PR-006"},
    "disbursement-worker": {"PR-006", "PR-007", "PR-009"},
    "ledger-export": set(),
    "fraud-scorer": {"PR-005", "PR-008"},
}
EXTRA = {
    "bare": ("A service called quiet-reporter that publishes to the topic daily-reports. Team data, cost center cc-1.",
             {"PR-009"}),
    "env-secret-internal": ("Service named recon-batch, internal only, reads the vendor token from an environment variable. "
                            "Team ops, cost center cc-9. Staging and prod.", {"PR-003"}),
    "prod-only-public": ("A service called status-page on Cloud Run for the public internet. Team web, cost center cc-7. "
                         "Prod only.", {"PR-009"}),
}
FLOORS = {"f1": 0.95, "fix_clears": 1.0, "pack_checks": 1.0}
REPORT = Path(__file__).resolve().parents[2] / "eval-report.md"


def cases() -> dict[str, tuple[str, set[str]]]:
    out = {k: (v["text"], LABELS[k]) for k, v in SAMPLES.items()}
    out.update(EXTRA)
    return out


def pack_problems(spec: dict, files: dict) -> list[str]:
    tf = files["main.tf"] + files["monitoring.tf"]
    bad = []
    if tf.count("{") != tf.count("}"):
        bad.append("unbalanced braces")
    if "roles/editor" in tf or "roles/owner" in tf:
        bad.append("basic role in pack")
    if re.search(r'value\s*=\s*"[^"$]*key', tf, re.I):
        bad.append("literal secret value")
    for t in spec["subscribes"]:
        if f'"{t}-dlq"' not in tf:
            bad.append(f"no dead-letter topic for {t}")
    if spec["data_class"] == "financial" and "_audit" not in tf:
        bad.append("no audit sink")
    if spec["ingress"] == "public" and spec["data_class"] == "financial":
        bad.append("public ingress")
    if "environment: prod" in files[".github/workflows/deploy.yml"] and "needs: apply-staging" not in files[".github/workflows/deploy.yml"] \
            and "staging" in spec["envs"]:
        bad.append("prod not gated on staging")
    return bad


def run() -> dict:
    per = {rid: {"tp": 0, "fp": 0, "fn": 0} for rid in rules.RULES}
    fix_ok = pack_ok = 0
    detail = []
    cs = cases()
    for name, (text, expected) in cs.items():
        spec, _ = extract(text)
        got = {f["rule_id"] for f in rules.evaluate(spec)}
        for rid in rules.RULES:
            per[rid]["tp"] += rid in got and rid in expected
            per[rid]["fp"] += rid in got and rid not in expected
            per[rid]["fn"] += rid not in got and rid in expected
        fixed = rules.apply_all(spec)
        cleared = not rules.evaluate(fixed)
        fix_ok += cleared
        problems = pack_problems(fixed, generate.pack(fixed))
        pack_ok += not problems
        detail.append({"case": name, "expected": sorted(expected), "got": sorted(got), "fix_clears": cleared, "pack_problems": problems})
    out = {}
    for rid, c in per.items():
        p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 1.0
        r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 1.0
        out[rid] = {**c, "precision": round(p, 3), "recall": round(r, 3),
                    "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}
    metrics = {"f1": round(min(m["f1"] for m in out.values()), 3), "fix_clears": round(fix_ok / len(cs), 3),
               "pack_checks": round(pack_ok / len(cs), 3)}
    passed = all(metrics[k] >= v for k, v in FLOORS.items())
    return {"per_rule": out, "metrics": metrics, "floors": FLOORS, "cases": detail, "passed": passed, "n_cases": len(cs)}


def report(res: dict) -> str:
    lines = [f"# Eval report ({res['n_cases']} labelled requests)", "", "| rule | tp | fp | fn | precision | recall | f1 |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {k} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']} | {m['recall']} | {m['f1']} |" for k, m in res["per_rule"].items()]
    lines += ["", "| metric | value | floor |", "|---|---|---|"]
    lines += [f"| {k} | {v} | {res['floors'][k]} |" for k, v in res["metrics"].items()]
    lines += ["", f"Regression gate: {'PASS' if res['passed'] else 'FAIL'}", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    res = run()
    REPORT.write_text(report(res))
    print(json.dumps(res["metrics"]), "PASS" if res["passed"] else "FAIL")
    sys.exit(0 if res["passed"] else 1)
