from __future__ import annotations

from collections import Counter
from math import fsum

from . import iac, lint
from .classify import place
from .model import Estate


def build(est: Estate, ask=None) -> dict:
    placements = {h.id: place(h, ask) for h in est.hosts}
    tf = iac.terraform(est, placements)
    runbook = iac.runbook(est, placements)
    counts = Counter(p.target for p in placements.values() if p.target != "manual-review")
    hours = [x["hours"] for w in runbook for x in w["hosts"]]
    return {
        "name": est.name,
        "hosts": len(est.hosts),
        "placements": [vars(p) for p in placements.values()],
        "waves": est.waves(),
        "runbook": runbook,
        "counts": dict(counts),
        "manual": sum(p.target == "manual-review" for p in placements.values()),
        "max_copy_hours": max(hours, default=0.0),
        "total_copy_hours": round(fsum(hours), 1),
        "artifacts": {
            "terraform": tf,
            "cloudformation": iac.cloudformation(est, placements),
            "jenkinsfile": iac.jenkinsfile(est),
            "consul": iac.consul_checks(est, placements),
        },
        "lint": [f.public() for f in lint.lint(tf)],
    }
