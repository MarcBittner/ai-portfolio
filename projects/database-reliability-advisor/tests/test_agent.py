import pytest

from dbra import agent, evaluate, skills, tools
from dbra.fleet import SCENARIOS, generate


def test_each_scenario_finds_its_stored_cause_and_fix():
    for sid, sc in SCENARIOS.items():
        inv = agent.investigate(sid, 1)
        c, p = inv["conclusion"], inv["proposal"]
        assert c["cause"] == sc.cause
        assert (p["kind"] if p else None) == sc.action
        assert (p["fix"] if p else None) == sc.fix


def test_false_alarm_is_not_confirmed_and_proposes_nothing():
    inv = agent.investigate("backup-blip", 0)
    assert not inv["conclusion"]["confirmed"] and inv["proposal"] is None
    assert {b["state"] for b in inv["board"]} == {"stood down"}
    assert "snapshot" in inv["cells"][1]["finding"]


def test_every_claim_cites_cells_that_exist():
    for sid in SCENARIOS:
        inv = agent.investigate(sid, 0)
        ids = {c["id"] for c in inv["cells"]}
        assert set(inv["conclusion"]["evidence"]) <= ids


def test_proposal_is_pending_and_mutating():
    p = agent.investigate("missing-index", 0)["proposal"]
    assert p["mutating"] and p["status"] == "pending"
    assert p["sql"].startswith("CREATE INDEX CONCURRENTLY")


def test_thresholds_come_from_the_runbook(monkeypatch):
    monkeypatch.setitem(skills.load()["alert-triage"], "confirm_ratio_p95_ms", 99.0)
    assert agent.investigate("missing-index", 0)["conclusion"]["verdict"] == "no_action"


def test_a_healthy_slow_query_is_not_blamed_for_drift():
    inv = agent.investigate("parameter-drift", 0)
    q = next(c for c in inv["cells"] if c.get("agent") == "query-agent")
    assert not q["supported"]
    assert inv["conclusion"]["value"] == "mysql-billing-2:innodb_buffer_pool_size"


def test_eval_passes_and_covers_every_class():
    rep = evaluate.run()
    assert rep["passed"] and set(rep["per_scenario"]) == set(SCENARIOS)


def test_eval_can_fail(monkeypatch):
    monkeypatch.setitem(agent.CAUSE_SKILL, "missing_index", "connection-leak")
    rep = evaluate.run(range(2))
    assert rep["per_scenario"]["missing-index"]["retrieval"] == 0.0 and not rep["passed"]


def test_skill_search_prefers_the_matching_runbook():
    assert skills.search("replica lag bulk write job backfill")[0]["skill"] == "replication-lag"
    assert skills.search("zzzz qqqq") == []


def test_tools_reject_bad_specs():
    fl = generate("missing-index", 0)
    for bad in ({"tool": "drop_table"}, {"tool": "metric", "host": "x", "name": "p95_ms"},
                {"tool": "metric", "host": "pg-orders-1", "name": "secrets"},
                {"tool": "slow_queries", "group_by": "sql"}, {"tool": "explain",
                                                              "fingerprint": "x"}, "nope"):
        with pytest.raises(tools.ToolError):
            tools.run(fl, bad)


def test_generation_is_deterministic():
    a, b = generate("replica-lag", 4), generate("replica-lag", 4)
    assert a.series == b.series and a.slow == b.slow
