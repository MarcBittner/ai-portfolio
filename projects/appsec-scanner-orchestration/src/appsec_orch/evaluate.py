from __future__ import annotations

import json

from appsec_orch.chains import build
from appsec_orch.core import evaluate_findings, naive_baseline, run_pipeline
from appsec_orch.kyverno import for_findings


def evaluate() -> dict:
    p = run_pipeline()
    f = p["findings"]
    orchestrated, naive = evaluate_findings(f), naive_baseline(p["raw"])
    checks = {
        "raw_lines": len(p["raw"]),
        "after_dedupe": len(f),
        "no_missed_true_positive": orchestrated["missed"] == 0,
        "fewer_false_alarms": orchestrated["false_alarms"] < naive["false_alarms"],
        "chains_found": len(build(f)),
        "policies_generated": len(for_findings(f)),
    }
    return {"orchestrated": orchestrated, "naive": naive, "checks": checks,
            "pass": checks["no_missed_true_positive"] and checks["fewer_false_alarms"] and checks["chains_found"] == 2}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
