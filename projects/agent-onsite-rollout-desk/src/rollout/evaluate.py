"""Regression gate: every site against every fault, diagnosed and fixed offline."""

from . import agent, doctor, sites


def run_eval() -> dict:
    cases = []
    for site in sites.SITES:
        for fault, spec in sites.FAULTS.items():
            cfg = sites.apply_fault(sites.site_config(site), fault)
            diag = doctor.diagnose(agent.run(cfg, use_model=False))
            if spec["layer"] == "unknown":
                passed = diag["verdict"] == "unknown"
            else:
                fixed = agent.run(doctor.apply_fix(cfg, diag.get("fault") or ""), use_model=False)
                passed = diag.get("fault") == fault and fixed["ok"]
            cases.append({"site": site, "fault": fault, "layer": spec["layer"], "passed": passed})
    by_layer: dict[str, dict] = {}
    for case in cases:
        row = by_layer.setdefault(case["layer"], {"passed": 0, "total": 0})
        row["total"] += 1
        row["passed"] += case["passed"]
    return {"gate_passed": all(c["passed"] for c in cases), "by_layer": by_layer,
            "cases": cases}


if __name__ == "__main__":
    report = run_eval()
    for layer, row in report["by_layer"].items():
        print(f"{layer:15} {row['passed']}/{row['total']}")
    print("GATE", "PASSED" if report["gate_passed"] else "FAILED")
    raise SystemExit(0 if report["gate_passed"] else 1)
