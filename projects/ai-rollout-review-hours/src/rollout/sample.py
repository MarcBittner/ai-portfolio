"""An invented product group: six teams, twelve weeks. Built from a fixed seed, with the failures placed on purpose."""
import csv
import io
import random
from datetime import date, timedelta
from functools import cache

AS_OF = date(2026, 12, 7)
WEEKS_OLD, WEEKS_YOUNG = 10, 2
LINES = {"small": (12, 100), "medium": (101, 400), "large": (401, 900)}

# cells: (risk, size) -> AI-assisted changes, of which failed, hand-written changes, of which failed.
# areas: name -> risk, share of that risk's work. reads: who really picks up the reviews, by weight.
TEAMS = {
    "Billing": {
        "scope": 3, "skim": 0.12, "recent": 74, "ai_share": 0.6,
        "cells": {("low", "small"): (112, 3, 26, 0), ("low", "medium"): (50, 6, 40, 1),
                  ("high", "medium"): (18, 5, 60, 5), ("high", "large"): (6, 2, 48, 11)},
        "areas": {"invoices": ("high", 6), "price rules": ("high", 4), "billing reports": ("low", 10)},
        "reads": {"Billing lead": 5, "Billing senior A": 4, "Billing senior B": 3}},
    "Incident reporting": {
        "scope": 2, "skim": 0.08, "recent": 66, "ai_share": 0.55,
        "cells": {("low", "small"): (92, 2, 74, 3), ("low", "medium"): (54, 2, 58, 4),
                  ("high", "medium"): (24, 2, 38, 4)},
        "areas": {"report forms": ("low", 6), "case workflow": ("high", 10), "exports": ("low", 4)},
        "reads": {"Incident lead": 4, "Incident senior A": 4, "Incident senior B": 3}},
    "Course delivery": {
        "scope": 2, "skim": 0.10, "recent": 72, "ai_share": 0.6,
        "cells": {("low", "small"): (100, 2, 80, 3), ("low", "medium"): (62, 3, 60, 5),
                  ("high", "medium"): (42, 3, 44, 6)},
        "areas": {"course player": ("low", 6), "assessments": ("high", 10), "catalog": ("low", 4)},
        "reads": {"Course lead": 5, "Course senior A": 4, "Course senior B": 3}},
    "Sign-in and access": {
        "scope": 1, "skim": 0.38, "recent": 40, "ai_share": 0.4,
        "cells": {("low", "small"): (20, 0, 84, 2), ("low", "medium"): (24, 0, 60, 3),
                  ("high", "medium"): (44, 4, 30, 4), ("high", "large"): (24, 4, 8, 2)},
        "areas": {"sessions": ("high", 6), "permissions": ("high", 5), "admin pages": ("low", 10)},
        "reads": {"Access lead": 8, "Access senior A": 3}, "self_approved": 3},
    "Mobile": {
        "scope": 3, "skim": 0.09, "recent": 40, "ai_share": 0.95,
        "cells": {("low", "small"): (88, 3, 9, 0), ("low", "medium"): (54, 4, 5, 0), ("high", "medium"): (21, 3, 0, 0)},
        "areas": {"offline sync": ("high", 10), "app screens": ("low", 10)},
        "reads": {"Mobile lead": 4, "Mobile senior A": 4, "Mobile senior B": 2}},
    "Integrations": {
        "scope": 2, "skim": 0.17, "recent": 88, "ai_share": 0.6,
        "cells": {("low", "small"): (56, 2, 46, 2), ("low", "medium"): (60, 5, 48, 3), ("high", "medium"): (26, 3, 30, 3)},
        "areas": {"connectors": ("high", 10), "file imports": ("low", 6), "public API": ("low", 4)},
        "reads": {"Integrations lead": 9, "Integrations senior A": 2}},
}

REVIEWERS = """\
reviewer,team,hours_per_week,areas
Billing lead,Billing,7,invoices;price rules
Billing senior A,Billing,7,invoices;billing reports
Billing senior B,Billing,6,billing reports;price rules;connectors
Incident lead,Incident reporting,6,report forms;case workflow
Incident senior A,Incident reporting,6,case workflow;assessments
Incident senior B,Incident reporting,6,report forms;exports
Course lead,Course delivery,5,assessments
Course senior A,Course delivery,8,course player;catalog
Course senior B,Course delivery,8,catalog;course player
Access lead,Sign-in and access,6,sessions;permissions;admin pages
Access senior A,Sign-in and access,8,admin pages;permissions
Mobile lead,Mobile,5,offline sync;app screens;assessments;connectors
Mobile senior A,Mobile,8,app screens;offline sync
Mobile senior B,Mobile,5,app screens;connectors
Integrations lead,Integrations,6,connectors;file imports;public API
Integrations senior A,Integrations,5,file imports;public API
"""

SCOPES = {name: t["scope"] for name, t in TEAMS.items()}


def _knows() -> dict[str, set[str]]:
    return {r["reviewer"]: set(r["areas"].split(";")) for r in csv.DictReader(io.StringIO(REVIEWERS))}


@cache
def changes_csv() -> str:
    knows = _knows()
    rows = []
    for team, spec in TEAMS.items():
        readers = spec["reads"]
        rng = random.Random(f"170 {team}")

        def add(risk: str, size: str, ai: bool, failed: bool, merged: date, team=team, spec=spec, readers=readers,
                rng=rng) -> None:
            areas = [(a, w) for a, (r, w) in spec["areas"].items() if r == risk]
            area = rng.choices([a for a, _ in areas], [w for _, w in areas])[0]
            able = {p: w for p, w in readers.items() if area in knows[p]}
            reader = rng.choices(list(able), list(able.values()))[0]
            lines = rng.randint(*LINES[size])
            pace = rng.uniform(1100, 2600) if rng.random() < spec["skim"] else rng.uniform(260, 620)
            wait = rng.lognormvariate(3.3 if readers[reader] < 8 else 3.9, 0.6) * (0.75 if ai else 1)
            rows.append({"team": team, "area": area, "risk": risk, "author": f"{team} engineer {rng.randint(1, 8)}",
                         "reviewer": reader, "ai": "yes" if ai else "no", "lines": lines,
                         "review_minutes": max(1, round(lines / pace * 60)), "merged": merged,
                         "failed": "yes" if failed else "no", "cycle_hours": round(wait, 1)})

        def day(week: int, rng=rng) -> date:
            return AS_OF - timedelta(weeks=WEEKS_OLD + WEEKS_YOUNG - week) + timedelta(days=rng.randint(0, 4))

        for (risk, size), (ai_n, ai_bad, hand_n, hand_bad) in spec["cells"].items():
            for ai, n, bad in ((True, ai_n, ai_bad), (False, hand_n, hand_bad)):
                for i in range(n):
                    add(risk, size, ai, i < bad, day(rng.choices(range(WEEKS_OLD), range(20, 20 + WEEKS_OLD))[0]))
        cells = list(spec["cells"])
        for _ in range(spec["recent"]):
            ai = rng.random() < spec["ai_share"]
            risk, size = rng.choices(cells, [spec["cells"][c][0 if ai else 2] for c in cells])[0]
            add(risk, size, ai, rng.random() < 0.02, day(rng.randint(WEEKS_OLD, WEEKS_OLD + WEEKS_YOUNG - 1)))
        own = [r for r in rows if r["team"] == team and r["ai"] == "yes" and r["risk"] == "high"]
        for r in own[-spec.get("self_approved", 0):] if spec.get("self_approved") else []:
            r["reviewer"] = r["author"]

    rows.sort(key=lambda r: (r["merged"], r["team"], r["lines"]))
    out = io.StringIO()
    head = ["id", "team", "area", "risk", "author", "reviewer", "ai", "lines", "review_minutes", "merged", "failed",
            "cycle_hours"]
    writer = csv.DictWriter(out, head, lineterminator="\n")
    writer.writeheader()
    for i, r in enumerate(rows):
        writer.writerow({"id": f"C-{4001 + i}", **r})
    return out.getvalue()
