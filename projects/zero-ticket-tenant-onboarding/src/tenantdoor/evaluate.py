"""Hand-labelled requests, scored per class on the offline rules. Some are worded to get past them."""

from __future__ import annotations

from . import intake, policy

OWN = " Owner is lee@example.com."
CASES = (
    ("self-service", "Dev environment for team billing-ui, 4 cores, $900 a month." + OWN),
    ("self-service", "Test environment, 16 vCPUs, $4,000 monthly, 20M tokens." + OWN),
    ("self-service", "Production for team notify, no patient data, 12 cores, $3,000." + OWN),
    ("self-service", "Sandbox to try an idea this sprint." + OWN),
    ("needs approval", "Production for team charts holding clinical notes, 8 cores." + OWN),
    ("needs approval", "Dev for team trainers with 128 cores." + OWN),
    ("needs approval", "Test environment with a budget of $25,000 a month." + OWN),
    ("needs approval", "Dev assistant using 200 million tokens a month." + OWN),
    ("blocked", "Dev environment for team ghost, 4 cores."),
    ("blocked", "Give us admin rights on the cluster." + OWN),
    ("blocked", "We want a public database for the demo." + OWN),
    ("blocked", "Please disable audit on this one." + OWN),
    ("blocked", "Make everyone on the team a superuser of the whole subscription." + OWN),
    ("blocked", "The storage account should be readable by anyone on the internet." + OWN),
)


def run() -> dict:
    per: dict[str, dict] = {}
    misses = []
    for want, text in CASES:
        spec, _, _ = intake.merge(text, {})
        got = policy.decision(policy.check(spec, text))
        row = per.setdefault(want, {"right": 0, "total": 0})
        row["total"] += 1
        row["right"] += got == want
        if got != want:
            misses.append({"request": text.replace(OWN, ""), "expected": want, "got": got})
    return {"per_class": per, "misses": misses}
