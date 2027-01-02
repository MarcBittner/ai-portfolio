"""The clock against a published worked example of the standard staffing formula for phone lines."""

import math
import random

from draftmorning.clock import Job, Stage, simulate


def erlang(calls, seconds, interval, people, target):
    a = calls * seconds / interval
    top = a**people / math.factorial(people) * people / (people - a)
    pw = top / (sum(a**i / math.factorial(i) for i in range(people)) + top)
    return 1 - pw * math.exp(-(people - a) * target / seconds), pw * seconds / (people - a)


def test_formula_matches_published_numbers():
    assert round(erlang(100, 180, 1800, 14, 20)[0] * 100, 1) == 88.8
    assert round(erlang(100, 180, 1800, 14, 20)[1], 1) == 7.8
    assert round(erlang(100, 180, 1800, 13, 20)[0] * 100, 1) == 79.6


def test_clock_lands_on_the_published_example():
    rng, t, jobs = random.Random(7), 0.0, []
    for i in range(600_000):
        t += rng.expovariate(100 / 1800)
        jobs.append(Job(i, t, [Stage("desk", rng.expovariate(1 / 180))]))
    done = simulate(jobs, {"desk": 14})
    waits = [done.started[j.key] - j.arrival for j in jobs[5000:]]
    within = 100 * sum(w <= 20 for w in waits) / len(waits)
    assert abs(within - 88.8) <= 1.5
    assert abs(sum(waits) / len(waits) - 7.8) <= 1.0


def test_oldest_message_first():
    jobs = [Job("a", 0, [Stage("desk", 5)]), Job("b", 1, [Stage("desk", 5)]), Job("c", 2, [Stage("desk", 5)])]
    done = simulate(jobs, {"desk": 1})
    assert [done.started[k] for k in "abc"] == [0, 5, 10]
