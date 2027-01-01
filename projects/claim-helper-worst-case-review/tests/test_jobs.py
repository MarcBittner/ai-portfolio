import itertools

from claimreview import gateway, jobs

from tests.jobs_by_hand import RIGHT

ALL_ON = (True, True, True)
# Where the rules disagree with the hand table. All four are honest jobs the rules stop; the README says why.
STOPPED = {30, 37, 38, 39}


def test_there_are_40_jobs():
    assert [n for n, _, _ in jobs.JOBS] == sorted(RIGHT)


def test_todays_rules_stop_no_job():
    assert set(jobs.count(ALL_ON, gateway.TODAY).values()) == {"alone"}


def test_prescribed_rules_against_the_hand_table():
    got = jobs.count(ALL_ON, gateway.PRESCRIBED)
    different = {n: got[n] for n in RIGHT if got[n] != RIGHT[n]}
    assert different == {n: "stopped" for n in STOPPED}


def test_a_job_that_needs_a_part_that_is_off_is_not_possible():
    for design in itertools.product([False, True], repeat=3):
        on = {p for p, there in zip(gateway.PARTS, design, strict=True) if there}
        got = jobs.count(design, gateway.PRESCRIBED)
        for n, _, calls in jobs.JOBS:
            assert (got[n] == "not possible") == (not jobs.parts_needed(calls) <= on)
