"""Three fictional teams. As-of date is fixed so the page reads the same every day."""

from __future__ import annotations

from datetime import date

AS_OF = date(2026, 12, 14)
CADENCE_DAYS = 14
MAX_ACTIVE_CHANGES = 3
AREAS = ["backend", "ui", "qa", "platform", "support"]


def _p(pid, area, change, why, signed=()):
    return {"id": pid, "area": area, "change": change, "why": why, "signed": list(signed)}


TEAMS = [
    {
        "id": "informal",
        "title": "Long-tenured team, informal habits",
        "blurb": "Eleven people, five areas, no written rhythm. Everyone knows what to do; nobody wrote it down.",
        "leads": {"backend": "Ines", "ui": "Tomas", "qa": "Priya", "platform": "Marcus", "support": "Dana"},
        "practices": [
            {"area": "backend", "name": "Code review by a second engineer", "verdict": "keep", "evidence": "Every merged change in the last 8 weeks had one."},
            {"area": "ui", "name": "Release by hand on Fridays", "verdict": "change", "evidence": "Two rollbacks in 8 weeks; one person knows the steps."},
            {"area": "qa", "name": "Regression pass before each release", "verdict": "keep", "evidence": "Caught 6 defects in the last 4 releases."},
            {"area": "platform", "name": "On-call by whoever is free", "verdict": "change", "evidence": "One person took 5 of the last 6 weeks."},
            {"area": "support", "name": "Requests arrive by direct message", "verdict": "change", "evidence": "Nothing records who asked or what was decided."},
            {"area": "backend", "name": "Planning", "verdict": "unknown", "evidence": "No one can say how work is chosen."},
        ],
        "priorities": [
            _p("p1", "ui", "Script and rehearse the Friday release", "Removes the single point of knowledge.", ["CTO", "Tomas"]),
            _p("p2", "platform", "Fair on-call rota with a named owner per incident", "One person is carrying the pager.", ["CTO"]),
            _p("p3", "support", "One intake queue for engineering requests", "Protects planned work.", []),
            _p("p4", "qa", "Replace the manual regression pass", "Seems slow.", ["CTO", "Priya"]),
        ],
        "members": [
            ("Ines", "backend", "2026-12-08", True), ("Omar", "backend", "2026-11-20", False),
            ("Lena", "backend", "2026-12-10", True), ("Tomas", "ui", "2026-12-02", True),
            ("Kofi", "ui", "2026-10-30", False), ("Priya", "qa", "2026-12-09", True),
            ("Jun", "qa", "2026-11-25", False), ("Marcus", "platform", "2026-12-04", True),
            ("Alva", "platform", "2026-11-03", False), ("Dana", "support", "2026-12-11", True),
            ("Rui", "support", "2026-11-18", False),
        ],
        "cycles": [(50, 41), (52, 38), (48, 40), (55, 37), (50, 39), (54, 36)],
        "capacity": 44,
        "planned_cycle": 54,
        "planning_dates": ["2026-08-17", "2026-09-04", "2026-09-30", "2026-10-12", "2026-11-09", "2026-11-23"],
    },
    {
        "id": "steady",
        "title": "Team with a rhythm that works",
        "blurb": "The baseline the other two are measured against: regular one-on-ones, a plan the team delivers.",
        "leads": {"backend": "Ines", "ui": "Tomas", "qa": "Priya", "platform": "Marcus", "support": "Dana"},
        "practices": [
            {"area": "backend", "name": "Code review by a second engineer", "verdict": "keep", "evidence": "Every merged change had one."},
            {"area": "ui", "name": "Scripted release with a checklist", "verdict": "keep", "evidence": "Zero rollbacks in 8 weeks."},
            {"area": "platform", "name": "Weekly on-call rota", "verdict": "keep", "evidence": "No one took more than 2 of 8 weeks."},
            {"area": "support", "name": "Intake queue, triaged Mondays", "verdict": "keep", "evidence": "Median reply under two days."},
        ],
        "priorities": [
            _p("p1", "backend", "Add a short written design note for large changes", "Helps new joiners.", ["CTO", "Ines"]),
            _p("p2", "qa", "Run the regression pass in the pipeline", "Frees two days each release.", ["CTO", "Priya"]),
        ],
        "members": [
            ("Ines", "backend", "2026-12-10", True), ("Omar", "backend", "2026-12-04", True),
            ("Tomas", "ui", "2026-12-09", True), ("Kofi", "ui", "2026-12-03", True),
            ("Priya", "qa", "2026-12-11", True), ("Marcus", "platform", "2026-12-08", True),
            ("Dana", "support", "2026-12-12", True), ("Rui", "support", "2026-12-02", True),
        ],
        "cycles": [(40, 38), (42, 40), (40, 39), (41, 40), (40, 40), (42, 39)],
        "capacity": 44,
        "planned_cycle": 42,
        "planning_dates": ["2026-09-07", "2026-09-21", "2026-10-05", "2026-10-19", "2026-11-02", "2026-11-16"],
    },
    {
        "id": "overloaded",
        "title": "Modernization starts, plan is too big",
        "blurb": "Leadership wants the new architecture milestones and the usual roadmap in the same cycle.",
        "leads": {"backend": "Ines", "ui": "Tomas", "qa": "Priya", "platform": "Marcus", "support": "Dana"},
        "practices": [
            {"area": "backend", "name": "Code review by a second engineer", "verdict": "keep", "evidence": "Every merged change had one."},
            {"area": "platform", "name": "Hand-built environments", "verdict": "change", "evidence": "Three days to stand one up."},
            {"area": "qa", "name": "Test data copied from production", "verdict": "change", "evidence": "Blocks sharing environments with contractors."},
        ],
        "priorities": [
            _p("p1", "platform", "Environments from code", "Needed before the first modernization milestone.", ["CTO", "Marcus"]),
            _p("p2", "qa", "Synthetic test data", "Unblocks contractors.", ["CTO", "Priya"]),
            _p("p3", "backend", "Split the billing module", "First modernization milestone.", ["CTO", "Ines"]),
            _p("p4", "ui", "Move to the new component library", "Part of modernization.", ["CTO", "Tomas"]),
            _p("p5", "support", "Self-serve status page", "Reduces tickets.", ["CTO", "Dana"]),
        ],
        "members": [
            ("Ines", "backend", "2026-12-09", True), ("Omar", "backend", "2026-12-01", True),
            ("Tomas", "ui", "2026-12-05", True), ("Kofi", "ui", "2026-11-14", True),
            ("Priya", "qa", "2026-12-10", True), ("Marcus", "platform", "2026-12-12", True),
            ("Alva", "platform", "2026-12-12", True), ("Dana", "support", "2026-12-11", True),
        ],
        "cycles": [(40, 36), (44, 33), (48, 32), (52, 31), (56, 30), (58, 29)],
        "capacity": 40,
        "planned_cycle": 58,
        "planning_dates": ["2026-09-07", "2026-09-21", "2026-10-05", "2026-10-19", "2026-11-02", "2026-11-16"],
    },
]
