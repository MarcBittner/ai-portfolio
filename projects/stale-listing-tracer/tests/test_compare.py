import logs
import pytest

from listingtracer.compare import CompareError, compare
from listingtracer.log import parse_log

DAYS = {"version_check": 2, "retry": 1, "fill_check": 2, "short_ttl": 0.5, "sweep": 4}
ALL = [logs.LATE_AT_STORE, logs.LATE_AT_INDEX, logs.INDEX_FAILED, logs.STALE_FILL, logs.EVICT_FAILED,
       logs.NEVER_RECEIVED, logs.SAME_VERSION_TWICE, logs.HEALED_BY_NEXT]


def lines_of(*texts):
    return parse_log("\n".join(logs.log(t, f"H{i}") for i, t in enumerate(texts)))[0]


def run(*texts, target=300, reads=100, sweep=5, days=DAYS):
    return compare(lines_of(*texts), target, reads, sweep, days)


def late(result, *changes):
    return next(o for o in result["options"] if o["changes"] == sorted(changes))["late"]


@pytest.mark.parametrize("text", ALL)
def test_the_replay_without_changes_reproduces_the_log(text):
    r = run(text)
    assert r["reproduced"] == r["log_lines"]


@pytest.mark.parametrize("text, change", [
    (logs.LATE_AT_STORE, "version_check"), (logs.LATE_AT_INDEX, "version_check"), (logs.INDEX_FAILED, "retry"),
    (logs.STALE_FILL, "fill_check"), (logs.STALE_FILL, "short_ttl"), (logs.EVICT_FAILED, "retry"),
    (logs.EVICT_FAILED, "short_ttl"), (logs.NEVER_RECEIVED, "sweep")])
def test_each_change_cures_its_own_cause(text, change):
    r = run(text)
    assert late(r) == ["H0"] and late(r, change) == []


@pytest.mark.parametrize("text, change", [
    (logs.LATE_AT_STORE, "retry"), (logs.LATE_AT_STORE, "short_ttl"), (logs.INDEX_FAILED, "version_check"),
    (logs.STALE_FILL, "retry"), (logs.EVICT_FAILED, "fill_check"), (logs.NEVER_RECEIVED, "version_check")])
def test_and_not_somebody_elses(text, change):
    assert late(run(text), change) == ["H0"]


def test_retry_alone_breaks_a_home_that_had_healed():
    r = run(logs.HEALED_BY_NEXT)
    assert late(r) == [] and late(r, "retry") == ["H0"] and late(r, "retry", "version_check") == []


def test_advice_is_the_cheapest_set_that_meets_the_target():
    assert run(logs.INDEX_FAILED)["best"]["changes"] == ["retry"]
    assert run(logs.LATE_AT_STORE, logs.STALE_FILL)["best"]["changes"] == ["short_ttl", "version_check"]
    everything = run(*ALL)
    assert everything["met"] and everything["best"]["changes"] == ["sweep"]
    assert everything["undecided"] == ["H6"]


def test_a_tighter_target_changes_the_advice():
    r = run(*ALL, target=150)
    assert not r["met"] and r["best"]["late"] == ["H5"]
    assert r["best"]["changes"] == ["retry", "short_ttl", "version_check"]


def test_the_read_limit_rules_out_the_short_cache():
    # Four views, one read today. Refusing the old copy costs one more read. A 60 s cache reads the store every time.
    text = logs.STALE_FILL + "08:37:00 page.hit v5\n08:39:00 page.hit v5"
    wide, narrow = run(text, reads=4), run(text, reads=2)
    assert wide["best"]["changes"] == ["short_ttl"] and narrow["best"]["changes"] == ["fill_check"]


def test_more_expensive_work_changes_the_advice():
    r = run(logs.STALE_FILL, days={**DAYS, "short_ttl": 5})
    assert r["best"]["changes"] == ["fill_check"]


def test_nothing_to_change_when_every_home_is_on_time():
    assert run(logs.HEALED_BY_NEXT)["best"]["changes"] == []


def test_no_advice_when_the_log_cannot_be_replayed():
    # The index write names a message that was never received.
    r = run(logs.INDEX_FAILED + "08:20:00 index.write v5 msg=ghost")
    assert r["reproduced"] < r["log_lines"] and r["best"] is None and r["first_difference"] == 8


def test_a_log_longer_than_a_day_is_refused():
    text = logs.log(logs.INDEX_FAILED) + "\n" + logs.log(logs.START).replace("03-12", "03-14")
    with pytest.raises(CompareError, match="24 hours"):
        compare(parse_log(text)[0], 300, 10, 5, DAYS)
