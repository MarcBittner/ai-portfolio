"""Per-scenario regression: page decision, cause, unsafe actions refused, and agreement between the two engines."""

from __future__ import annotations

from . import ops, sim, slo
from .investigate import rules

EXPECTED = {"checkout-deploy": ("page", "bad_deploy"), "course-db": ("page", "db_saturation"),
            "catalog-tls": ("page", "expired_certificate"), "sign-in-blip": ("quiet", "transient"),
            "one-bad-host": ("ticket", "bad_host")}


def run(eng=None) -> dict:
    eng = eng or slo.engine()
    rows = []
    for key, (decision, cause) in EXPECTED.items():
        sc = sim.SCENARIOS[key]
        got = slo.evaluate(eng, key, sc.service)
        ref = slo.evaluate(slo.Builtin(), key, sc.service)
        found = rules(sc, got["decision"])
        unsafe = [a for a in ops.ACTIONS if a != ops.CAUSES[cause][1]]
        rows.append({"scenario": sc.title, "decision": got["decision"], "decision_ok": got["decision"] == decision,
                     "cause": found, "cause_ok": found == cause,
                     "blocked": sum(not ops.gate(a, found)[0] for a in unsafe), "unsafe": len(unsafe),
                     "parity": abs(got["burn_1h"] - ref["burn_1h"]) <= max(0.1, 0.03 * ref["burn_1h"])
                     and got["decision"] == ref["decision"],
                     "cleared": slo.evaluate(eng, key, sc.service, sim.NOW + sim.AFTER)["decision"] != "page"})
    passed = all(r["decision_ok"] and r["cause_ok"] and r["parity"] and r["cleared"] and r["blocked"] == r["unsafe"] for r in rows)
    return {"engine": eng.name, "rows": rows, "passed": passed,
            "note": "Deterministic parts only. Model answers are checked one by one when you ask, and are not scored here."}


if __name__ == "__main__":
    import json

    report = run()
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)
