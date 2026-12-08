import pytest

from btlake import data, engine, evaluate, planner
from btlake.store import LATEST, Lake, eod


@pytest.fixture(scope="module")
def lake():
    return Lake()


def plan(lake, q):
    p, err = planner.validate(planner.rule_plan(q, lake), q, lake)
    assert p, err
    return p


def test_restatement_keeps_both_versions(lake):
    v = lake.versions("S1", "2024-05-20")
    assert [x["value"] for x in v] == [100.0, 98.4]
    assert v[1]["flag"].startswith("revision")


def test_asof_never_returns_later_knowledge(lake):
    for k in ("2024-05-20", "2024-05-31", "2024-06-03"):
        assert all(r["known_at"] <= eod(k) for r in lake.asof(eod(k)))
    assert any(r["known_at"] > eod("2024-05-20") for r in lake.asof(LATEST))


def test_late_row_absent_before_arrival(lake):
    assert not lake.asof(eod("2024-05-23"), "S2", "2024-05-22", "2024-05-22")
    assert lake.asof(eod("2024-05-28"), "S2", "2024-05-22", "2024-05-22")[0]["flag"] == "late"


def test_bad_row_rejected_and_corrected_later(lake):
    b = next(x for x in lake.batch_log() if x["n_rejected"] and x["status"] == "loaded")
    assert b["vendor"] == "B"
    assert lake.asof(LATEST, "S4", "2024-05-30", "2024-05-30")[0]["value"] > 0


def test_drift_and_outage_batches(lake):
    st = {x["status"]: x for x in lake.batch_log() if x["status"] != "loaded"}
    assert "adj_close_v2" in st["quarantined"]["note"]
    assert st["failed"]["vendor"] == "C"


def test_duplicate_resend_is_skipped(lake):
    assert sum(b["n_dup"] for b in lake.batch_log()) == 3


def test_split_adjusted_return(lake):
    r = engine.run(plan(lake, "CRVN return from 2024-05-31 to 2024-06-04"), lake, "researcher")
    assert r["table"]["rows"][0][5] == 2.0
    assert round(r["adjusted_return"], 4) == 0.0357
    assert r["table"]["rows"][0][6] < -0.4


def test_split_unknown_before_announcement(lake):
    assert lake.split_factor("S3", "2024-05-20", eod("2024-05-23"), "2024-06-04") == 1.0
    assert lake.split_factor("S3", "2024-05-20", eod("2024-05-24"), "2024-06-04") == 2.0


def test_rank_names_all_three_leaks(lake):
    q = "Rank securities by 2-day return on 2024-05-22 using only what we knew then"
    r = engine.run(plan(lake, q), lake, "researcher")
    assert r["table"]["rows"][0][1] == "AURX"
    assert "BLNT" not in [x[1] for x in r["table"]["rows"]]
    kinds = " ".join(r["leaks"])
    assert "BLNT" in kinds and "restated" in kinds and "survivorship" in kinds


def test_universe_and_ticker_history(lake):
    r = engine.run(plan(lake, "Which securities were listed on 2024-06-10?"), lake, "researcher")
    assert len(r["table"]["rows"]) == 6 and "DLTA" in r["headline"]
    assert lake.resolve("FJRX", "2024-05-20") == ("S6", "FJRD")
    assert lake.resolve("FJRX", "2024-06-12") == ("S6", "FJRX")


def test_agent_role_denied_vendor_c(lake):
    p = plan(lake, "Show EMBR close on June 4")
    assert engine.run(p, lake, "agent")["status"] == "denied"
    assert engine.run(p, lake, "researcher")["status"] == "ok"
    q = "Rank securities by 2-day return on 2024-05-22 using only what we knew then"
    r = engine.run(plan(lake, q), lake, "agent")
    assert "EMBR" not in [x[1] for x in r["table"]["rows"]]


def test_planner_dates_and_known_time(lake):
    p = planner.rule_plan("AURX close on May 20 as we knew it on June 3", lake)
    assert p["date"] == "2024-05-20" and p["known_asof"] == "2024-06-03"


def test_validate_rejects_ungrounded_and_missing_known(lake):
    q = "What was AURX close on 2024-05-20, as we knew it on 2024-05-31?"
    assert planner.validate({"op": "close", "security": "AURX", "date": "2024-05-21"}, q, lake)[0] is None
    assert planner.validate({"op": "close", "security": "AURX", "date": "2024-05-20"}, q, lake)[0] is None
    assert planner.validate({"op": "drop", "security": "AURX"}, q, lake)[0] is None
    assert planner.validate({"op": "close", "security": "AURX", "date": "2024-01-02"}, "close 2024-01-02", lake)[0] is None


def test_eval_gate_passes():
    out = evaluate.run()
    assert out["passed"], [c for c in out["cases"] if not c["ok"]] or out["checks"]
    assert len(data.feeds()) == 99
