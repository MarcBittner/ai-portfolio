"""Orders the fixes into six weeks. Each week also ships one thing a customer asked for."""
from __future__ import annotations

# Order is fixed by what each step depends on, not by how bad the gap looks.
STEPS = [
    ("secrets", 1, [], "Rotate the committed passwords and move them to environment settings",
     "Anyone with the repository can open the production database today."),
    ("deploy", 1, [], "Write one deploy command and have a second person run it",
     "Every later step ships through it, and the company stops depending on one person."),
    ("tests", 2, ["deploy"], "Record what the code about to change does today, as tests",
     "You can change it without changing a bill by accident. No coverage target, no rewrite."),
    ("ci", 3, ["tests"], "Run those tests on every push",
     "A broken change is caught before a person has to remember to check."),
    ("staging", 4, ["deploy", "ci"], "Stand up a staging copy with made-up data",
     "The GM can try a feature before customers see it."),
    ("flags", 5, ["staging"], "Add an on/off switch for new features",
     "Release to one friendly customer first; turning it off is not a deploy."),
    ("agents", 6, ["tests", "ci"], "Give coding agents the repository rules and let them open changes",
     "Agents come after tests and CI, so their work is checked by something other than trust."),
]


def plan(gaps: list[dict], backlog: list[str]) -> list[dict]:
    found = {g["id"] for g in gaps}
    steps = [{"id": k, "week": w, "title": t, "why": why, "after": [d for d in deps if d in found]}
             for k, w, deps, t, why in STEPS if k in found]
    weeks = []
    for week in range(1, 7):
        weeks.append({"week": week,
                      "fix": [s for s in steps if s["week"] == week],
                      "ship": backlog[week - 1] if week - 1 < len(backlog) else "Next item the GM picks"})
    return weeks
