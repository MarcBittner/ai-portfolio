from __future__ import annotations

import copy

from .cfn import template
from .diagnose import SAMPLES, diagnose
from .guard import HAND_BUILT, check
from .spec import FleetSpec, keywords

EXPECTED = {"overnight-batch": "ebs-throughput", "login-failures": "time-or-domain", "morning-slow": "lazy-load",
            "novel-wording": None, "vague": None}

LABELLED = [
    ("cpu-credits", ["CPUCreditBalance= 0"]),
    ("memory-pressure", ["Resource-Exhaustion-Detector Event 2004"]),
    ("boot-script", ["EC2Launch agent.log: error running user data"]),
    ("dns", ["DNS Client Events Event 1014"]),
    ("network-path", ["TcpTestSucceeded : False to port 1433"]),
]


def run() -> dict:
    rows = []
    for name, want in EXPECTED.items():
        s = SAMPLES[name]
        got = diagnose(s["ticket"], s["lines"])["cause"]
        rows.append({"case": name, "expected": want or "abstain", "got": got or "abstain", "ok": got == want})
    for want, lines in LABELLED:
        got = diagnose("", lines)["cause"]
        rows.append({"case": want, "expected": want, "got": got or "abstain", "ok": got == want})
    caught = {f["rule"] for f in check(HAND_BUILT)}
    clean = check(template(FleetSpec()))
    described = keywords("6 to 10 servers, Windows Server 2019, 2 TB, port 8443")
    intake_ok = described == {"windows": "2019", "min_size": 6, "max_size": 10, "data_gb": 2000, "port": 8443}
    broken = copy.deepcopy(template(FleetSpec()))
    broken["Resources"]["Launch"]["Properties"]["LaunchTemplateData"]["MetadataOptions"] = {}
    regressions = [f["rule"] for f in check(broken)]
    expected_rules = {f"G{i}" for i in range(1, 9)}
    return {"diagnosis": rows, "correct": sum(r["ok"] for r in rows), "total": len(rows),
            "rules_caught": len(caught & expected_rules), "rules_total": len(expected_rules),
            "generated_findings": len(clean), "intake_ok": intake_ok,
            "gate": all(r["ok"] for r in rows) and caught >= expected_rules and not clean and intake_ok and regressions == ["G1"]}


if __name__ == "__main__":
    import json
    import sys

    result = run()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["gate"] else 1)
