import pytest

from pipewatch import agent, query
from pipewatch.events import SCENARIOS, generate


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_root_cause_matches_stored_truth(sid):
    sc = SCENARIOS[sid]
    inv = agent.investigate(sid, 0)
    c = inv["conclusion"]
    assert c["cause"] == sc.cause
    assert (c["dimension"], c["value"]) == (sc.dimension, sc.value)
    assert (inv["proposal"]["kind"] if inv["proposal"] else None) == sc.action


def test_false_alarm_is_no_action_and_no_page():
    inv = agent.investigate("false-alarm", 0)
    assert inv["conclusion"]["verdict"] == "no_action"
    assert inv["conclusion"]["page"] == "none"
    assert inv["proposal"] is None
    assert {b["state"] for b in inv["board"]} == {"stood down"}


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_every_conclusion_cites_existing_cells(sid):
    inv = agent.investigate(sid, 0)
    ids = {c["id"] for c in inv["cells"]}
    assert inv["conclusion"]["evidence"]
    assert set(inv["conclusion"]["evidence"]) <= ids
    if inv["proposal"]:
        assert set(inv["proposal"]["evidence"]) <= ids


def test_proposed_action_is_pending_mutating_and_policy_checked():
    p = agent.investigate("schema-regression", 0)["proposal"]
    assert p["status"] == "pending" and p["mutating"] is True
    assert p["policy_ok"] and len(p["policy"]) == 3
    assert "sdk-3.8.1" in p["text"]


def test_real_incidents_page_only_on_a_fast_burn():
    pages = {sid: agent.investigate(sid, 0)["conclusion"]["page"] for sid in SCENARIOS}
    assert pages["schema-regression"] == "page"
    assert pages["false-alarm"] == "none"


def test_other_agents_close_once_one_claim_explains_the_bad_events():
    board = agent.investigate("noisy-project", 0)["board"]
    assert [b["state"] for b in board].count("supported") == 1
    assert [b["state"] for b in board].count("closed") == 2


def test_generation_is_deterministic_and_seeded():
    assert generate("schema-regression", 3) == generate("schema-regression", 3)
    assert generate("schema-regression", 3) != generate("schema-regression", 4)


def test_high_cardinality_dimension_is_actually_high():
    ev = generate("noisy-project", 0)
    assert len({e["project_id"] for e in ev}) > 200
    assert len({e["trace_id"] for e in ev}) == len(ev)


def test_contrast_finds_injected_value_first():
    ev = generate("druid-saturation", 1)
    slow = 1.5 * query.metric(
        [e for e in ev if e["stage"] == "druid-ingest" and e["ts"] < 2400], "p95")
    top = query.contrast(ev, "druid-ingest", "p95", slow)[0]
    assert (top["dimension"], top["value"]) == ("druid_node", "mm-3")


def test_backfill_proposes_pausing_the_dag_not_a_rollback():
    inv = agent.investigate("backfill-replay", 0)
    assert inv["proposal"]["kind"] == "pause_dag"
    assert "dag-backfill-sessions" in inv["proposal"]["text"]
    assert inv["conclusion"]["cause"] == "replay_duplicates"


def test_pipeline_view_flags_the_alerting_stage():
    inv = agent.investigate("schema-regression", 0)
    row = next(r for r in inv["pipeline"] if r["stage"] == "stream-proc")
    assert row["drop_incident"] > 10 * max(row["drop_baseline"], 0.01)
    assert {r["stage"] for r in inv["pipeline"]} == set(
        c for c in ("collector", "kafka", "stream-proc", "druid-ingest", "mongo-sink",
                    "airflow-rollup"))
