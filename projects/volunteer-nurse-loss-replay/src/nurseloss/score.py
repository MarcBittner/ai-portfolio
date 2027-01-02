"""Holds the count against the answers written down before the files were made. The count never imports this."""

import csv
from pathlib import Path

from .season import DATA, OFFICE, STEP_LABEL, Season, best, name

OUTCOME = {"ready": "ready", "gave_up": "gave up", "waiting": "still waiting", "silent": "silent"}


def score(season: Season, folder: Path = DATA) -> dict:
    with (folder / "truth.csv").open(newline="", encoding="utf-8") as f:
        truth = {r["ApplicationId"]: r for r in csv.DictReader(f) if r["Counted"] == "yes"}
    people: dict[str, list] = {}
    for app, row in truth.items():
        people.setdefault(row["Person"], []).append(app)

    def judge(units: list, words_of_their_own: bool) -> dict:
        unit_of = {r.record.id: i for i, unit in enumerate(units) for r in unit}
        wrong = []
        for apps in people.values():
            right = truth[apps[0]]
            held = sorted({unit_of[a] for a in apps if a in unit_of})
            said = [best(units[i]) for i in held]

            def same(x, right=right) -> bool:
                if words_of_their_own:  # a report only says at which step, and aboard or not
                    return x.step == right["Step"] and (x.outcome == "ready") == (right["Outcome"] == "ready")
                return (x.step, x.outcome) == (right["Step"], right["Outcome"])

            if len(said) == 1 and same(said[0]):
                continue
            record = season.reading[apps[0]].record

            def words(step: str, outcome: str) -> str:
                if words_of_their_own:
                    return "ready" if outcome == "ready" else f"lost at {STEP_LABEL[step]}"
                return f"{STEP_LABEL[step]}, {OUTCOME[outcome]}"

            wrong.append({"name": name(record), "office": OFFICE[record.office],
                          "right": words(right["Step"], right["Outcome"]),
                          "said": " and ".join(words(x.step, x.outcome) for x in said),
                          "twice": len(said) > 1})
        joined = sum(len({truth[r.record.id]["Person"] for r in unit if r.record.id in truth}) > 1 for unit in units)
        return {"wrong": sorted(wrong, key=lambda w: w["name"]), "wrongly_joined": joined, "entries": len(units)}

    return {"applications": season.applications, "nurses": len(people),
            "ours": judge(season.people, False), "reports": judge(season.files, True),
            "left_for_a_person": len(season.grouped.waiting)}
