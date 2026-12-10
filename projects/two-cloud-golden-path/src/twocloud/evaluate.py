"""Offline eval: request findings and change-gate verdicts against hand labels, per rule."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from . import gate, generate, rules
from .data import SAMPLES
from .intake import extract

LABELS = {
    "transcript-scorer": {"GP-001", "GP-002", "GP-003", "GP-004", "GP-005", "GP-006"},
    "simulation-api": {"GP-006", "GP-007", "GP-009"},
    "report-export": set(),
    "gpu-batch": {"GP-008"},
}
EXTRA = {
    "bare": ("A service called quiet-reporter on AWS. Team data, cost center cc-1.", {"GP-009"}),
    "env-secret-internal": ("Service named recon-batch, internal only, reads the vendor token from an environment variable. "
                            "Team ops, cost center cc-9. Staging and prod.", {"GP-003"}),
    "public-no-sensitive": ("A service called status-page on Cloud Run for the public internet. Team web, cost center cc-7. "
                            "Staging and prod.", {"GP-004"}),
}
GATE_LABELS = {
    "open-db": {"CG-001", "CG-002"}, "quick-key": {"CG-003", "CG-004"}, "quiet-pager": {"CG-007", "CG-008"},
    "scale-up": set(), "longer-retention": set(),
}
GATE_EXTRA = {
    "all-users": ('+  member = "allUsers"', {"CG-001"}),
    "no-encryption": ("+  storage_encrypted = false", {"CG-005"}),
    "root-container": ('+  user = "root"', {"CG-006"}),
    "short-retention": ("-  retention_in_days = 2190\n+  retention_in_days = 30", {"CG-009"}),
    "wildcard": ('+  Action = ["s3:*"]', {"CG-003"}),
    "secret-reference": ('+  secret_arn = "arn:aws:secretsmanager:us-east-1:111122223333:secret:x"', set()),
    "edited-redrive": ("-  redrive_policy = jsonencode({ maxReceiveCount = 5 })\n+  redrive_policy = jsonencode({ maxReceiveCount = 3 })", set()),
}
FLOORS = {"request_f1": 0.95, "gate_f1": 0.95, "fix_clears": 1.0, "pack_passes_gate": 1.0}
REPORT = Path(__file__).resolve().parents[2] / "eval-report.md"


def _score(rule_ids, pairs) -> dict:
    out = {}
    for rid in rule_ids:
        tp = sum(rid in got and rid in want for got, want in pairs)
        fp = sum(rid in got and rid not in want for got, want in pairs)
        fn = sum(rid not in got and rid in want for got, want in pairs)
        p = tp / (tp + fp) if tp + fp else 1.0
        r = tp / (tp + fn) if tp + fn else 1.0
        out[rid] = {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3),
                    "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}
    return out


def run() -> dict:
    cases = {k: (v["text"], LABELS[k]) for k, v in SAMPLES.items()} | EXTRA
    pairs, fix_ok, pack_ok = [], 0, 0
    for text, want in cases.values():
        spec, _ = extract(text)
        pairs.append(({f["rule_id"] for f in rules.evaluate(spec)}, want))
        fixed = rules.apply_all(spec)
        fix_ok += not rules.evaluate(fixed)
        pack_ok += all(gate.check(body)["passed"] for path, body in generate.pack(fixed).items() if path.endswith((".tf", ".hcl")))
    changes = {k: (v["diff"], GATE_LABELS[k]) for k, v in gate.CHANGES.items()} | GATE_EXTRA
    gate_pairs = [({v["rule_id"] for v in gate.check(d)["violations"]}, want) for d, want in changes.values()]
    per = _score(rules.RULES, pairs)
    per_gate = _score([r[0] for r in gate.ADDED + gate.REMOVED], gate_pairs)
    metrics = {"request_f1": min(m["f1"] for m in per.values()), "gate_f1": min(m["f1"] for m in per_gate.values()),
               "fix_clears": round(fix_ok / len(cases), 3), "pack_passes_gate": round(pack_ok / len(cases), 3)}
    return {"per_rule": per | per_gate, "metrics": metrics, "floors": FLOORS, "n_cases": len(cases) + len(changes),
            "passed": all(metrics[k] >= v for k, v in FLOORS.items())}


def report(res: dict) -> str:
    lines = [f"# Eval report ({res['n_cases']} labelled cases)", "", "| rule | tp | fp | fn | precision | recall | f1 |", "|---|---|---|---|---|---|---|"]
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
