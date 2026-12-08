import pytest

from pipe_ops import agent, query
from pipe_ops.events import SCENARIOS, generate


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
    p = agent.investigate("bad-deploy", 0)["proposal"]
    assert p["status"] == "pending" and p["mutating"] is True
    assert "previous build" in p["text"]


def test_other_agents_close_once_one_claim_explains_the_bad_events():
    board = agent.investigate("noisy-brand", 0)["board"]
    assert [b["state"] for b in board].count("supported") == 1
    assert [b["state"] for b in board].count("closed") == 2


def test_generation_is_deterministic_and_seeded():
    assert generate("bad-deploy", 3) == generate("bad-deploy", 3)
    assert generate("bad-deploy", 3) != generate("bad-deploy", 4)


def test_high_cardinality_dimension_is_actually_high():
    ev = generate("noisy-brand", 0)
    assert len({e["brand"] for e in ev}) > 200
    assert len({e["batch_id"] for e in ev}) == len(ev)


def test_contrast_finds_injected_value_first():
    ev = generate("traffic-spike", 1)
    top = query.contrast(ev, "ingest", "p95", 400.0)[0]
    assert (top["dimension"], top["value"]) == ("node_pool", "pool-spot-b")


def test_every_proposal_carries_a_draft_pull_request_that_is_not_applied():
    for sid, sc in SCENARIOS.items():
        p = agent.investigate(sid, 0)["proposal"]
        if sc.action is None:
            assert p is None
            continue
        assert p["draft_pr"]["diff"].strip() and p["draft_pr"]["path"]
        assert "not applied" in p["draft_pr"]["status"]


def test_cost_cell_names_the_source_that_spiked_in_the_provider_incident():
    inv = agent.investigate("provider-maintenance", 0)
    cost = next(c for c in inv["cells"] if c["title"].startswith("Cost per source"))
    assert "tiktok-ads" in cost["finding"]


def test_ground_truth_is_not_readable_from_the_events():
    ev = generate("traffic-spike", 0)
    assert not {"cause", "truth", "scenario"} & set(ev[0])
