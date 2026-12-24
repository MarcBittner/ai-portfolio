"""The sample and random logs: the replay is exact, and every plan ends with three right screens."""
import random

import pytest

from listingtracer.compare import compare
from listingtracer.log import Line, parse_log
from listingtracer.pipeline import Delivery, Schedule, replay, schedule_from
from listingtracer.repair import apply_actions
from listingtracer.sample import START, sample_log
from listingtracer.trace import trace

DAYS = {"version_check": 2, "retry": 1, "fill_check": 2, "short_ttl": 0.5, "sweep": 4}


def test_the_sample_holds_every_cause():
    lines, problems = parse_log(sample_log())
    homes = trace(lines, 300)["homes"]
    found = sorted((f["hop"], f["cause"]) for h in homes if h["verdict"] == "wrong" for f in h["faults"])
    assert not problems and found == (
        [("feed", "never_received")] + [("index", "failed_write")] * 2 + [("index", "late_overwrite")] * 2
        + [("page", "failed_evict")] + [("page", "stale_fill")] * 2 + [("store", "late_overwrite")] * 3)
    assert [h["verdict"] for h in homes[11:13]] == ["conflict", "in_time"]


def test_the_advice_on_the_sample_follows_the_target():
    lines, _ = parse_log(sample_log())
    five, two = compare(lines, 300, 8, 5, DAYS), compare(lines, 120, 8, 5, DAYS)
    assert five["reproduced"] == five["log_lines"] == len(lines)
    assert five["met"] and five["best"]["changes"] == ["sweep"]
    assert not two["met"] and two["best"]["changes"] == ["retry", "short_ttl", "version_check"]
    assert len(two["best"]["late"]) == 1


def random_schedule(seed: int) -> Schedule:
    r = random.Random(seed)
    s = Schedule(end=START + 3_600_000)
    for n in range(12):
        home, price = f"R{n}", r.randrange(300, 900) * 1000
        s.known.append(Line(START + n, "store.checkpoint", home, 1, "for_sale", price))
        t = START
        for ver in range(2, 2 + r.randint(0, 4)):
            t += r.randint(1000, 600_000)
            status = r.choice(("for_sale", "pending", "sold"))
            s.known.append(Line(t, "feed.published", home, ver, status, price - ver))
            for copy in range(r.choice((1, 1, 2))):
                x = Line(t + r.randint(100, 400_000), "feed.received", home, ver, status, price - ver, f"m{n}-{ver}-{copy}")

                def fails():
                    return "timeout" if r.random() < 0.2 else None
                s.deliveries.append(Delivery(x, r.randint(10, 5000), fails(), r.randint(10, 60_000), fails(),
                                             r.randint(10, 5000), fails()))
        for _ in range(r.randint(0, 25)):
            s.views.append((START + r.randint(100, 3_590_000), home, r.randint(10, 3000)))
    s.views.append((s.end, "R0", 0))
    return s


@pytest.mark.parametrize("seed", range(40))
def test_random_logs(seed):
    source = random_schedule(seed)
    text = "\n".join(x.dump() for x in replay(source)[0])
    lines, problems = parse_log(text)
    assert not problems
    again, _ = replay(schedule_from(lines))
    assert [x.dump() for x in again] == text.splitlines()

    wrong = [h["home"] for h in trace(lines, 0)["homes"] if h["verdict"] == "wrong"]
    if wrong:
        after, _ = apply_actions(lines, [{"type": "repair", "homes": wrong}])
        assert {h["verdict"] for h in trace(after, 0)["homes"]} == {"right"}

    guarded, _ = replay(source, ("version_check", "retry", "fill_check"))
    assert {h["verdict"] for h in trace(guarded, 0)["homes"]} == {"right"}
