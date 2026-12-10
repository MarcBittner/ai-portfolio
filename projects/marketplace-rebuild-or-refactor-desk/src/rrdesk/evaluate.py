"""Scores the keyword reader on labelled notes. The set is small and hand written: it catches
regressions in the rules, it does not measure accuracy on real notes."""

import json

from rrdesk import notes

CASES = [
    ("structural", "The schema cannot support a second currency without a copy of every table."),
    ("structural", "The data model assumes a buyer belongs to exactly one license."),
    ("structural", "Events are fire and forget, so the design has no way to replay them."),
    ("structural", "Tenancy was never part of it; adding a second tenant means a second deployment."),
    ("code", "The tax calculation is copied into three services."),
    ("code", "These two modules import each other and nobody dares touch them."),
    ("code", "The checkout file is tangled and every fix causes another bug."),
    ("toil", "Somebody restarts the importer every Monday."),
    ("toil", "We provision each new customer by hand."),
    ("toil", "Certificate renewal is a manual runbook."),
    ("waste", "The database is over-provisioned for current load."),
    ("waste", "Half the worker nodes sit idle overnight."),
    ("preference", "I would love to try a new framework here."),
    ("preference", "Everyone else uses GraphQL now."),
    ("preference", "It would be nicer in Rust."),
]
FLOOR = 0.85


def run() -> dict:
    per: dict[str, list[int]] = {}
    misses = []
    for want, note in CASES:
        got = notes.by_rules(note)["label"]
        hit = per.setdefault(want, [0, 0])
        hit[0] += got == want
        hit[1] += 1
        if got != want:
            misses.append({"note": note, "expected": want, "got": got})
    right = sum(h for h, _ in per.values())
    return {"per_class": {k: {"right": h, "of": n} for k, (h, n) in per.items()},
            "right": right, "of": len(CASES), "floor": FLOOR,
            "pass": right / len(CASES) >= FLOOR, "misses": misses}


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=1))
    raise SystemExit(0 if report["pass"] else 1)
