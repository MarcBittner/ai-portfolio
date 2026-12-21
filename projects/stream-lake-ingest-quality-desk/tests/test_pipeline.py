import pytest
from lake_desk.lakesql import CANNED, run_select
from lake_desk.pipeline import Pipeline
from lake_desk.stream import Stream


def drained(defects=True, n=3000):
    p = Pipeline(Stream())
    inj = p.stream.produce(n, defects)
    while sum(p.lag()):
        p.step()
    return p, inj


def test_clean_stream_lands_every_event_once():
    p, _ = drained(defects=False, n=1000)
    s = p.state()
    assert s["silver"] == 1000 and s["quarantine"] == {} and s["duplicates_dropped"] == 0


def test_defects_are_split_into_silver_dupes_and_quarantine():
    p, inj = drained()
    s = p.state()
    assert s["duplicates_dropped"] == inj["duplicate"] > 0
    assert sum(s["quarantine"].values()) == inj["bad_schema"] + inj["late"]
    assert s["silver"] + sum(s["quarantine"].values()) + s["duplicates_dropped"] == s["bronze_reads"]


def test_crash_before_commit_replays_without_double_counting():
    p = Pipeline(Stream())
    p.stream.produce(1500, False)
    p.step()
    p.crash(0)
    assert p.state()["dead"] == [0]
    while sum(p.lag()):
        p.step()
    s = p.state()
    assert s["replayed_after_crash"] > 0
    assert s["silver"] == 1500 and s["duplicates_dropped"] == s["replayed_after_crash"]


def test_every_partition_has_an_owner_after_crash():
    p = Pipeline(Stream())
    p.crash(1)
    owned = sorted(x for w, ps in p.assignment().items() if w != 1 for x in ps)
    assert owned == list(range(6))


def test_lag_slo_flips_with_backlog():
    p = Pipeline(Stream())
    p.stream.produce(2000, False)
    assert not p.state()["lag_ok"]
    while sum(p.lag()):
        p.step()
    assert p.state()["lag_ok"]


def test_canned_queries_run_and_writes_refused():
    p, _ = drained()
    for q in CANNED.values():
        assert run_select(p.db, q)["rows"]
    with pytest.raises(ValueError):
        run_select(p.db, "DELETE FROM silver")
    with pytest.raises(ValueError):
        run_select(p.db, "SELECT 1; DROP TABLE silver")
