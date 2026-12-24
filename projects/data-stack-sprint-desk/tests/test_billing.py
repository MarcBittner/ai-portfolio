import random

import numpy as np
import pytest

from stackdesk import billing


def billed(runs, suspend):
    a = np.array(runs, float)
    return billing.billed_seconds(a[:, 0], a[:, 1], suspend)


@pytest.mark.parametrize("runs,suspend,seconds", [
    ([(0, 30)], 60, 90),                              # 30 s of work, then 60 s idle before it suspends
    ([(0, 30), (80, 100)], 60, 160),                  # the second query lands while it is still awake
    ([(0, 30), (91, 100)], 60, 90 + 69),              # one second later it has gone to sleep and starts again
    ([(0, 1)], 10, 60),                               # every start is billed for at least a minute
    ([(0, 300), (10, 20), (350, 360)], 60, 420),      # a short query inside a long one does not end the session
])
def test_billed_seconds_by_hand(runs, suspend, seconds):
    assert billed(runs, suspend) == seconds


def test_two_jobs_that_keep_each_other_awake_save_little_alone_and_everything_together():
    a = [(t, t + 300) for t in range(0, 3600, 600)]
    b = [(t + 300, t + 600) for t in range(0, 3600, 600)]
    both = billed(a + b, 300)
    assert both == 3900
    assert both - billed(b, 300) == 300
    assert both - billed(a, 300) == 300
    # Half of the work each, so a share of the bill would have promised 1950.


def test_replay_agrees_with_a_second_by_second_clock():
    rng = random.Random(7)
    for _ in range(200):
        runs = [(s, s + rng.randint(1, 90)) for s in (rng.randint(0, 2000) for _ in range(rng.randint(1, 25)))]
        suspend = rng.choice([60, 120, 300])
        on, idle, total = False, 0, 0
        starts = {s for s, _ in runs}
        for t in range(3000):
            busy = any(s <= t < e for s, e in runs)
            if busy:
                on, idle = True, 0
            elif on and (idle := idle + 1) > suspend and t not in starts:
                on = False
            total += on
        assert billed(runs, suspend) == total


def test_a_warehouse_that_never_suspends_is_billed_to_the_end():
    a = np.array([(0, 10), (500, 510)], float)
    assert billing.billed_seconds(a[:, 0], a[:, 1], 0, until=1000) == 1000


def test_a_slower_load_does_the_work_of_the_runs_it_replaces():
    s = np.arange(0, 6 * 3600, 3600.0)
    start, end = billing.thin(s, s + 100, every=3 * 3600, carry=1)
    assert start.tolist() == [0, 3 * 3600]
    # Runs 1 and 2 roll into run 3; runs 4 and 5 have no later run, so they are charged to the last one kept.
    assert (end - start).tolist() == [100, 500]
    start, end = billing.thin(s, s + 100, every=3 * 3600, carry=0)
    assert (end - start).tolist() == [100, 100]
    start, end = billing.thin(s, s + 100, every=3 * 3600, carry=0.5)
    assert (end - start).tolist() == [100, 300]


def test_statements_of_one_run_are_kept_or_dropped_together():
    s = np.array([h * 3600 + k for h in range(6) for k in (0, 110)], float)
    start, end = billing.thin(s, s + 100, every=3 * 3600, carry=0)
    assert start.tolist() == [0, 110, 3 * 3600, 3 * 3600 + 110]
    assert (end - start).tolist() == [100] * 4


def test_connector_rows_are_priced_from_the_expensive_end():
    tiers = [(1.0, 500.0), (5.0, 350.0), (None, 200.0)]
    assert billing.connector_cost(500_000, tiers) == 250
    assert billing.connector_cost(6_000_000, tiers) == 500 + 4 * 350 + 200
    # Half of the rows go, but only 200 + 2 x 350 of the 2,100 with them.
    assert billing.connector_cost(6_000_000, tiers) - billing.connector_cost(3_000_000, tiers) == 900
