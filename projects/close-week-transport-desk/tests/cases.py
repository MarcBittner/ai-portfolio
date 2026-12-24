from datetime import date, datetime

from transportdesk.models import Calendar, Desk, Imported, Person, Transport

FIRST, SECOND, FREEZE, REOPEN = date(2026, 9, 28), date(2026, 9, 29), date(2026, 9, 30), date(2026, 10, 8)


def tr(id, day, objects, **kw):
    base = dict(
        title=f"Change {id}", developer="Dev", approver="Owner", test="passed", watcher="Analyst",
        miss_cost=1000, watch_hours=1, rework_hours=4,
    )
    return Transport(id=id, released=datetime(2026, 9, day, 12), objects=objects.split(), **{**base, **kw})


def prod(id, day, objects):
    return Imported(id=id, title=f"Live {id}", released=datetime(2026, 9, day, 12), objects=objects.split())


def desk(*queue, production=(), nights=1, dev=40, analyst=40):
    return Desk(
        calendar=Calendar(first=FIRST, second=SECOND, freeze=FREEZE, reopen=REOPEN, nights=nights),
        queue=list(queue), production=list(production),
        team=[Person(name="Dev", hours=dev), Person(name="Analyst", hours=analyst)],
    )


def random_desk(rng):
    objects = ["O1", "O2", "O3"]
    queue = []
    for i in range(rng.randint(2, 5)):
        due = rng.choice([None, SECOND])
        queue.append(tr(
            f"T{i}", 10 + i, " ".join(rng.sample(objects, rng.randint(1, 2))), uses=rng.sample(objects, rng.randint(0, 1)),
            test=rng.choice(["passed"] * 5 + ["open", "failed"]), test_due=due, in_close=rng.random() < 0.3,
            approver=rng.choice(["Owner"] * 6 + ["Dev"]), miss_cost=rng.randint(1, 50) * 100, day_cost=rng.randint(0, 3) * 50,
            watch_hours=rng.randint(0, 6), rework_hours=rng.randint(0, 6), clean=rng.random() < 0.3,
        ))
    live = [prod(f"P{i}", rng.choice([1, 1, 11, 13]), o) for i, o in enumerate(rng.sample(objects, 2))]
    return desk(*queue, production=live, nights=rng.choice([1, 2]), dev=rng.randint(4, 14), analyst=rng.randint(2, 14))
