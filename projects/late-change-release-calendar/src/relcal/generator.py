"""300 made-up calendars from one seed, 75 of each kind of trouble, planned both ways.

Run `python -m relcal.generator` to write sample/comparison.json again.
"""

import json
import random
from datetime import date, timedelta

from relcal.checker import check
from relcal.dates import add_workdays, next_night, workday_on_or_after
from relcal.manual import settle
from relcal.model import SAMPLE, Calendar, Client, Release
from relcal.planner import collisions, plan, score

SEED = 20270111
PER_KIND = 75
KINDS = {
    frozenset(): "No collision",
    frozenset({"test system"}): "Test system only",
    frozenset({"waiting"}): "Waiting only",
    frozenset({"test system", "waiting"}): "Both at once",
}
TODAY = date(2027, 1, 11)
HOLIDAYS = frozenset({date(2027, 1, 18), date(2027, 2, 15)})


def _client(rng, name):
    freezes = ()
    if rng.random() < 0.3:
        first = TODAY + timedelta(weeks=rng.randint(2, 8))
        freezes = ((first, first + timedelta(days=4)),)
    return Client(name=name, weekday=rng.choice((1, 3, 3, 5)), start_hour=21, end_hour=3,
                  nth=rng.choice((None, None, None, 3)), month_end_freeze=rng.random() < 0.25, freezes=freezes)


def draw(rng):
    """One calendar that holds when the shared change is on time, and how late that change then comes."""
    clients = {name: _client(rng, name) for name in ("A", "B", "C", "D", "E", "F")}
    one = timedelta(days=1)
    free, releases, live = TODAY, [], {}
    shared = rng.randrange(0, 4)
    for index, name in enumerate(clients):
        waits = tuple(k for k in live if rng.random() < (0.4 if k == f"R{shared}" else 0.08))[:2]
        system, acceptance = rng.randint(2, 4), rng.randint(1, 2)
        ready = max([free + timedelta(days=rng.choice((0, 0, 2, 5, 9)))] + [live[k] + one for k in waits])
        ready = workday_on_or_after(ready, HOLIDAYS)
        end = add_workdays(ready, system + acceptance, HOLIDAYS)
        go = next_night(clients[name], max([end + one] + [live[k] + one for k in waits]), HOLIDAYS)
        if rng.random() < 0.25:
            go = next_night(clients[name], go + one, HOLIDAYS)
        key = f"R{index}"
        releases.append(Release(key=key, name=f"Release {index + 1}", team=f"Team {index + 1}", client=name,
                                ready=ready, system_days=system, acceptance_days=acceptance, old_date=go,
                                contract=go + timedelta(days=rng.choice((0, 7, 14, 21, 35))), waits_for=waits,
                                shared=index == shared, backout_plan="redeploy"))
        free, live[key] = end + one, go
    cal = Calendar(today=TODAY, holidays=HOLIDAYS, clients=clients, releases=tuple(releases))
    return cal, rng.randint(1, 4)


def calendars(per_kind=PER_KIND, seed=SEED):
    rng = random.Random(seed)
    found = {kind: [] for kind in KINDS}
    while any(len(v) < per_kind for v in found.values()):
        cal, weeks = draw(rng)
        late = cal.late(weeks)
        kind = frozenset(c.kind for c in collisions(late))
        if len(found[kind]) < per_kind:
            found[kind].append(late)
    return {KINDS[kind]: v for kind, v in found.items()}


def measure(group):
    totals = {"calendars": len(group), "same_dates": 0, "broken": 0,
              "planner": {"contract_days_missed": 0, "releases_moved": 0, "calendars_with_no_date_missed": 0},
              "one_by_one": {"contract_days_missed": 0, "releases_moved": 0, "calendars_with_no_date_missed": 0}}
    for cal in group:
        result = plan(cal)
        hand = settle(cal)
        totals["broken"] += bool(check(cal, result))
        totals["same_dates"] += all(hand[k].go == result.placements[k].go for k in hand)
        for label, placements in (("planner", result.placements), ("one_by_one", hand)):
            over, moved, _ = score(cal, placements)
            totals[label]["contract_days_missed"] += over
            totals[label]["releases_moved"] += moved
            totals[label]["calendars_with_no_date_missed"] += over == 0
    return totals


def comparison(per_kind=PER_KIND, seed=SEED):
    return {"seed": seed, "kinds": {name: measure(group) for name, group in calendars(per_kind, seed).items()}}


if __name__ == "__main__":
    (SAMPLE / "comparison.json").write_text(json.dumps(comparison(), indent=2) + "\n")
