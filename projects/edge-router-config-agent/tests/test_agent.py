import pytest

from edge_agent import agent, query
from edge_agent.events import SCENARIOS, generate


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_root_cause_matches_stored_truth(sid):
    sc = SCENARIOS[sid]
    inv = agent.investigate(sid, 0)
    c = inv["conclusion"]
    assert c["cause"] == sc.cause
    assert (c["dimension"], c["value"]) == (sc.dimension, sc.value)
    assert (inv["proposal"]["kind"] if inv["proposal"] else None) == sc.action


def test_false_alarm_is_no_action():
    inv = agent.investigate("false-alarm", 0)
    assert inv["conclusion"]["verdict"] == "no_action"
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


def test_proposed_action_is_pending_and_mutating():
    p = agent.investigate("bad-rule-push", 0)["proposal"]
    assert p["status"] == "pending" and p["mutating"] is True
    assert "previous" in p["text"] or "sin-1" in p["text"] or p["rule"]


def test_other_agents_close_once_one_claim_explains_the_bad_events():
    board = agent.investigate("noisy-tenant", 0)["board"]
    assert [b["state"] for b in board].count("supported") == 1
    assert [b["state"] for b in board].count("closed") == 2


def test_generation_is_deterministic_and_seeded():
    assert generate("bad-rule-push", 3) == generate("bad-rule-push", 3)
    assert generate("bad-rule-push", 3) != generate("bad-rule-push", 4)


def test_high_cardinality_dimension_is_actually_high():
    ev = generate("noisy-tenant", 0)
    assert len({e["customer_id"] for e in ev}) > 200
    assert len({e["pop"] for e in ev}) == 8
    assert len({e["trace_id"] for e in ev}) == len(ev)


def test_contrast_finds_injected_value_first():
    ev = generate("pop-saturation", 1)
    top = query.contrast(ev, "rest-api", "p95", 400.0)[0]
    assert (top["dimension"], top["value"]) == ("pop", "sin-1")
