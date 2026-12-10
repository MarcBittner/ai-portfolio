import pytest

from whtune import history, tuner
from whtune.cases import BAD_PROPOSALS
from whtune.history import Query
from whtune.replay import Rejected, simulate, validate, verify

CON = history.build()


def _wh(name):
    return history.warehouse(CON, name), history.queries(CON, name)


def test_oversized_dashboards_downsized_without_spill():
    wh, qs = _wh("BI_DASHBOARDS")
    best = tuner.deterministic(qs, wh)
    r = verify(qs, wh, best)
    assert best["size"] == "SMALL" and r["saving_pct"] > 50
    assert r["proposed"]["spills"] == 0
    assert r["proposed"]["p95_s"] <= r["current"]["p95_s"] * 1.1


def test_idle_analyst_warehouse_keeps_size_cuts_suspend():
    wh, qs = _wh("ADHOC_ANALYST")
    best = tuner.deterministic(qs, wh)
    assert best == {"size": "MEDIUM", "auto_suspend": 60}


def test_right_sized_etl_abstains():
    wh, qs = _wh("ETL_NIGHTLY")
    assert tuner.deterministic(qs, wh) is None


@pytest.mark.parametrize("bad", BAD_PROPOSALS, ids=lambda b: b["id"])
def test_bad_proposals_rejected(bad):
    wh, qs = _wh(bad["warehouse"])
    with pytest.raises(Rejected):
        verify(qs, wh, bad["proposal"])


@pytest.mark.parametrize("p", [{"size": "SMALL", "auto_suspend": "60"},
                               {"size": "SMALL", "auto_suspend": True},
                               {"size": None, "auto_suspend": 60},
                               {"size": "SMALL", "auto_suspend": 10},
                               "SMALL"])
def test_validate_rejects_malformed(p):
    with pytest.raises(Rejected):
        validate(p)


def test_no_change_rejected():
    wh, qs = _wh("BI_DASHBOARDS")
    with pytest.raises(Rejected, match="changes nothing"):
        verify(qs, wh, {"size": "large", "auto_suspend": 600})


def test_billing_minimum_and_cold_resume():
    qs = [Query("a", 0, 10, 1.0, 1), Query("b", 1000, 10, 1.0, 1)]
    s = simulate(qs, "XSMALL", 60)
    assert s["cold_starts"] == 2
    assert s["billed_hours"] == round(2 * (10 + 1.5 + 60) / 3600, 2)
    one = simulate([Query("a", 0, 1, 1.0, 1)], "XSMALL", 30)
    assert one["billed_hours"] == round(60 / 3600, 2)


def test_spill_when_memory_exceeds_size():
    _, spilled = history.exec_seconds(10, 0.1, 4, "SMALL")
    _, fine = history.exec_seconds(10, 0.1, 4, "MEDIUM")
    assert spilled and not fine


def test_rollout_has_apply_watch_revert():
    wh, _ = _wh("BI_DASHBOARDS")
    steps = tuner.rollout(wh, "SMALL", 300, 3.85)
    assert "WAREHOUSE_SIZE = 'SMALL'" in steps[0]["sql"]
    assert "WAREHOUSE_SIZE = 'LARGE'" in steps[-1]["sql"]


def test_parse_model_reply():
    assert tuner.parse('ok {"size": "SMALL", "auto_suspend": 120} done') == {
        "size": "SMALL", "auto_suspend": 120}
    with pytest.raises(ValueError):
        tuner.parse("no idea")
