"""Gives the usual way the parts that serve it best on ten days of its own (seeds 101-110)."""

import json

from make_yards import DATA, yard

from haulplan import check, search, usual

# Cars of this kind to a truck: nine down to four.
CHOICES = [usual.FULL // n for n in (9, 8, 7, 6, 5, 4)]
KINDS = [k for k in json.loads((DATA / "kinds.json").read_text()) if k != "tall van"]


def score(parts, days):
    late = cars = cost = 0
    for day in days:
        plan, _, _ = usual.plan(day, {**parts, "tall van": parts["van"]}, search.load_truck())
        result = check.check(day, plan)
        assert not result["problems"], result["problems"]
        late, cars, cost = late + len(result["late"]), cars + result["cars"], cost + result["cost"]
    return late, -cars, cost


if __name__ == "__main__":
    days = [yard(seed) for seed in range(101, 111)]
    best = None
    for start in CHOICES[:4]:
        parts = dict.fromkeys(KINDS, start)
        value = score(parts, days)
        changed = True
        while changed:
            changed = False
            for kind in KINDS:
                for choice in CHOICES:
                    trial = {**parts, kind: choice}
                    if (new := score(trial, days)) < value:
                        parts, value, changed = trial, new, True
        print(start, value, parts, flush=True)
        if best is None or value < best[0]:
            best = (value, parts)
    parts = {**best[1], "tall van": best[1]["van"]}
    (DATA / "parts.json").write_text(json.dumps(parts, indent=1) + "\n")
