"""The count held against the answers written down first. Two kinds of fault, never one total."""
import csv
from pathlib import Path

NOT_COUNTED = {"unknown-status", "not-a-nurse"}


def answers(folder):
    with open(Path(folder) / "answers.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["Person"] not in NOT_COUNTED]
    person_of = {r["ApplicationId"]: r["Person"] for r in rows}
    truth = {r["Person"]: (int(r["Step"]), r["Outcome"]) for r in rows if r["Counted"] == "1"}
    return rows, person_of, truth


def wrongly_joined(groups, person_of):
    return sum(len({person_of[a] for a in g if a in person_of}) - 1 for g in groups if set(g) & set(person_of))


def ours(result, folder):
    _, person_of, truth = answers(folder)
    wrong, twice = [], 0
    for name, right in truth.items():
        mine = [p for p in result.people if any(person_of.get(a) == name for a in p.apps)]
        if len(mine) > 1:
            twice += 1
            wrong.append((name, "counted twice", mine[0], right))
        elif (mine[0].step, mine[0].outcome) != right:
            wrong.append((name, "wrong step or outcome", mine[0], right))
    return {"nurses": len(truth), "wrong": len(wrong), "twice": twice,
            "joined": wrongly_joined([p.apps for p in result.people], person_of),
            "waits": sum(p.kind == "waits" for p in result.pairs), "faults": wrong}


def reports(result, folder):
    _, person_of, truth = answers(folder)
    wrong = twice = waiting = 0
    for name, (step, outcome) in truth.items():
        rows = [r for r in result.reports.rows if any(person_of.get(a) == name for a in r.apps)]
        if len(rows) > 1:
            twice += 1
            wrong += 1
            continue
        row = rows[0]
        if outcome == "ready":
            wrong += not row.ready
        elif row.ready or outcome != "gave_up" or row.step != step:
            wrong += 1
            waiting += not row.ready and outcome in ("waiting", "silent")
    return {"nurses": len(truth), "wrong": wrong, "twice": twice, "waiting_as_lost": waiting,
            "joined": wrongly_joined([r.apps for r in result.reports.rows], person_of)}
