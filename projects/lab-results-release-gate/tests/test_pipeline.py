from datetime import date

import pytest

from labgate import count, files, generator, pipeline

# Written by hand from the product files: which products wait when these tests are held.
BY_HAND = {
    ("binding",): {"potency-table", "selectivity-profile", "training-set", "compound-ranking", "review-pack"},
    ("growth-a",): {"potency-table", "training-set", "compound-ranking", "review-pack"},
    ("growth-b",): {"potency-table", "training-set", "compound-ranking", "review-pack"},
    ("selectivity",): {"selectivity-profile", "compound-ranking", "review-pack"},
    ("liver",): {"safety-flags", "liver-report", "review-pack"},
    ("heart",): {"safety-flags", "heart-watchlist", "review-pack"},
    ("liver", "selectivity"): {"selectivity-profile", "safety-flags", "liver-report", "compound-ranking", "review-pack"},
}


@pytest.fixture(scope="module")
def limits():
    return count.calibrate(generator.past_deliveries()[:30])


@pytest.mark.parametrize("held", list(BY_HAND))
def test_dagster_blocks_exactly_the_products_below_a_held_test(held):
    assert pipeline.waiting(frozenset(held), "failed") == BY_HAND[held]


def test_holding_the_whole_delivery_stops_every_product():
    assert pipeline.waiting(frozenset({"heart"}), "whole") == set(files.products())


def test_a_warning_holds_nothing_and_marks_what_is_below(limits):
    run = pipeline.run(generator.prepared("changed-units"), "warn", limits)
    assert run.waiting == set()
    assert run.warned == BY_HAND[("liver", "selectivity")]
    assert {"liver", "selectivity"} <= run.loaded


def test_the_prepared_morning(limits):
    run = pipeline.run(generator.prepared("changed-units"), "failed", limits)
    assert run.waiting == BY_HAND[("liver", "selectivity")]
    assert run.loaded == set(generator.TESTS) - {"liver", "selectivity"}
    assert run.checks_run["review-pack"] == (20, 24)  # all six tests lie below it


def test_a_held_delivery_recovers_when_the_laboratory_sends_it_right(limits):
    delivery = generator.prepared("changed-units")
    for test in ("liver", "selectivity"):
        for row in delivery.feeds[test].rows:
            row.unit = "uM"  # the laboratory confirms and resends with the true label
    assert pipeline.run(delivery, "failed", limits).waiting == set()


@pytest.mark.parametrize("key", list(generator.PREPARED))
def test_prepared_deliveries_with_the_calibrated_limits(key, limits):
    expected = {
        "changed-units": {"selectivity": "stop", "liver": "stop"},
        "relabelled": {},
        "new-series": {},
        "control-doubts": {"binding": "person", "heart": "person"},
        "half-and-weight": {"growth-b": "stop", "liver": "stop"},
    }[key]
    run = pipeline.run(generator.prepared(key), "failed", limits)
    assert {t: f.verdict for t, f in run.findings.items() if f.verdict != "use"} == expected


def test_a_date_moves_only_when_the_wait_is_longer_than_the_days_to_spare():
    assert pipeline.move(date(2027, 3, 11), days_to_spare=1, wait=2) == date(2027, 3, 12)
    assert pipeline.move(date(2027, 3, 11), days_to_spare=2, wait=2) == date(2027, 3, 11)
    assert pipeline.move(date(2027, 3, 12), days_to_spare=0, wait=2) == date(2027, 3, 16)  # over a weekend
