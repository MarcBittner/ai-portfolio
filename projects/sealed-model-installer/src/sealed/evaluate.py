"""Offline eval against hand-written answer keys. No model is involved."""

from __future__ import annotations

from . import ask, installer, report
from .environment import parse
from .scenarios import QUESTIONS, SCENARIOS


def run() -> dict:
    envs = []
    for name, s in SCENARIOS.items():
        env = parse(s["text"])
        found = sorted(f["code"] for f in installer.findings(env))
        envs.append({"environment": name, "expected": sorted(s["expect"]), "found": found, "match": found == sorted(s["expect"]),
                     "left_after_fixes": len(installer.findings(installer.apply_fixes(env)))})
    classes: dict[str, list[int]] = {}
    for q, want in QUESTIONS:
        row = classes.setdefault(want or "decline (not in report)", [0, 0])
        row[0] += ask.route(q) == want
        row[1] += 1

    env = parse(SCENARIOS["sealed"]["text"])
    rep = report.build(env.partner, installer.install(env, "eval", installer.plan_hash(env)))
    caught = {how: not report.verify(report.tamper(rep, how), report.public_key())["valid"] for how in ("add-connection", "hide-evidence", "resign")}
    gate = {
        "environments matched": all(e["match"] for e in envs),
        "fixes leave nothing open": all(e["left_after_fixes"] == 0 for e in envs),
        "questions routed or declined correctly": all(a == b for a, b in classes.values()),
        "genuine report verifies": report.verify(rep, report.public_key())["valid"],
        "every altered report rejected": all(caught.values()),
    }
    return {"environments": envs, "questions": {k: {"correct": a, "total": b} for k, (a, b) in classes.items()}, "altered_reports_rejected": caught, "gate": gate, "passed": all(gate.values())}


if __name__ == "__main__":
    import json
    import sys

    result = run()
    print(json.dumps(result, indent=1))
    sys.exit(0 if result["passed"] else 1)
