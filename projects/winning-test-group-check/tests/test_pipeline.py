import numpy as np
import pytest
from helpers import by_key

from groupcheck.build import SEED, cell_counts, run_pipeline
from groupcheck.check import check
from groupcheck.shape import CELLS, USERS
from groupcheck.synth import prepared_events

DAY = 86_400


def events(rows):
    keys = ("user_id", "event", "seconds", "phone", "language", "source", "app_age", "version")
    return {k: np.array([row[i] for row in rows]) for i, k in enumerate(keys)}


def user(who, event, seconds, language="en", version="new"):
    return (who, event, seconds, "iphone", language, "advert", "current", version)


def test_one_row_per_user_language_at_first_opening_and_seven_days(tmp_path):
    rows = [
        user(1, "first_open", 100), user(1, "version_shown", 120),
        user(1, "first_open", 3 * DAY, language="es"),  # the same user again, in another language
        user(1, "trial_started", 4 * DAY, language="es"),
        user(2, "first_open", 100, version="old"), user(2, "version_shown", 120, version="old"),
        user(2, "trial_started", 100 + 8 * DAY, version="old"),  # a day too late
        user(3, "first_open", 100), user(3, "version_shown", 120),
        user(3, "trial_started", 100 + 7 * DAY),  # the last second that counts
    ]
    daily, report = run_pipeline(events(rows), tmp_path)
    counts = cell_counts(daily)
    english = counts[CELLS.index(("iphone", "en", "advert", "current"))]
    assert english.tolist() == [1, 0, 2, 2]
    assert counts.sum() == english.sum()
    assert (report["first_openings"], report["users"]) == (4, 3)
    assert {t["status"] for t in report["tests"]} == {"pass"}


def test_dbt_data_test_fails_for_a_user_shown_both_versions(tmp_path):
    rows = [user(1, "first_open", 100), user(1, "version_shown", 120),
            user(1, "version_shown", 130, version="old")]
    with pytest.raises(RuntimeError, match="data test"):
        run_pipeline(events(rows), tmp_path)


@pytest.fixture(scope="module")
def prepared(tmp_path_factory):
    daily, report = run_pipeline(prepared_events(SEED), tmp_path_factory.mktemp("prepared"))
    return daily, report, cell_counts(daily)


def test_the_prepared_test_counts_every_user_once(prepared):
    _, report, counts = prepared
    assert report["users"] == USERS < report["first_openings"]
    assert counts[:, [0, 2]].sum() == USERS


def test_all_days_count_for_a_group_that_was_up_in_week_one_only(prepared):
    daily, _, counts = prepared

    def change(first_day, last_day):
        part = cell_counts([r for r in daily if first_day <= r[1] <= last_day])
        group = by_key(check(part, 0.10))["source", "friend"]
        return group["change"]

    assert change(0, 6) > change(7, 27)
    assert change(7, 27) < by_key(check(counts, 0.10))["source", "friend"]["change"] < change(0, 6)


def test_the_answer_for_the_prepared_test_at_each_limit(prepared):
    counts = prepared[2]
    five, ten, fifteen = (check(counts, limit) for limit in (0.05, 0.10, 0.15))
    assert ten["total"]["change"] == pytest.approx(0.041, abs=0.005)
    assert ten["headline"] == (
        "Release to ten groups. Stop for Spanish. Keep testing for tablets: 35 more days."
    )
    assert ten["notes"] == ["Android looks weaker only because most Spanish speakers use it."]
    assert five["headline"].startswith("Release to nine groups. Stop for Spanish.")
    assert fifteen["headline"] == "Release to eleven groups. Stop for Spanish."
    assert five["run_days"] > ten["run_days"] > fifteen["run_days"]
