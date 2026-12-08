import pytest

from edge_agent import agent, query, replay, router
from edge_agent.events import SCENARIOS


@pytest.mark.parametrize("sid", [s for s, sc in SCENARIOS.items() if sc.action])
def test_every_agent_proposal_passes_its_own_replay(sid):
    p = agent.investigate(sid, 0)["proposal"]
    assert p["replay"]["safe"], p["replay"]["checks"]
    assert p["rule"]["match"]["service"] == SCENARIOS[sid].alert_service
    assert p["replay"]["after"] < p["replay"]["before"]


def test_wrong_rule_is_unsafe_because_it_does_not_fix_the_alert():
    ev = agent.events_for("pop-saturation", 0)
    r = replay.replay(ev, "rest-api", "p95", 300.0, "pop", "iad-1")
    assert not r["safe"]
    assert not next(c for c in r["checks"] if c["name"] == "fixes the alert")["ok"]


def test_broad_rule_fails_blast_radius_even_if_it_covers_the_errors():
    ev = agent.events_for("bad-rule-push", 0)
    r = replay.replay(ev, "rest-api", "error_rate", 300.0, "rule_version", "rules-v41")
    assert not next(c for c in r["checks"] if c["name"] == "blast radius")["ok"]
    assert not r["safe"]


def test_shifting_actions_check_capacity_of_the_rest():
    ev = agent.events_for("pop-saturation", 0)
    r = replay.replay(ev, "rest-api", "p95", 300.0, "pop", "sin-1")
    assert [c["name"] for c in r["checks"]][-1] == "capacity of the rest"


def test_unknown_dimension_has_no_mitigation():
    with pytest.raises(query.QueryError):
        replay.replay([], "rest-api", "p95", 1.0, "trace_id", "x")


def test_api_blocks_approval_of_a_failed_replay(client, monkeypatch):
    inv = client.post("/api/investigations", json={"scenario": "bad-rule-push"}).json()
    from edge_agent import api
    api._inv[inv["id"]]["proposal"]["replay"]["safe"] = False
    assert client.post(f"/api/investigations/{inv['id']}/approve").status_code == 409
    assert client.post(f"/api/investigations/{inv['id']}/reject").status_code == 200


def test_replay_endpoint_validates_a_visitor_rule(client):
    ok = client.post("/api/replay", json={"scenario": "pop-saturation",
                                          "dimension": "pop", "value": "sin-1"}).json()
    assert ok["safe"]
    bad = client.post("/api/replay", json={"scenario": "pop-saturation",
                                           "dimension": "pop", "value": "iad-1"}).json()
    assert not bad["safe"]
    assert client.post("/api/replay", json={"scenario": "pop-saturation",
                                            "dimension": "trace_id",
                                            "value": "x"}).status_code == 422
    assert client.post("/api/replay", json={"scenario": "nope", "dimension": "pop",
                                            "value": "x"}).status_code == 404


def test_router_home_route_and_failover():
    d = router.decide("cust-0042", "north-america-east")
    assert (d["pop"], d["origin"]) == ("iad-1", "us-east-1")
    d = router.decide("cust-0042", "north-america-east", down_origins=["us-east-1"])
    assert d["origin"] == "eu-central-1"


def test_residency_forbids_failover():
    d = router.decide("cust-0007", "asia", down_origins=["eu-central-1"])
    assert not d["routed"] and "forbid" in d["summary"]


def test_pinned_pop_and_drain_fallback():
    assert router.decide("cust-0101", "europe")["pop"] == "sfo-1"
    d = router.decide("cust-0101", "europe", drained_pops=["sfo-1"])
    assert d["pop"] == "fra-1"


def test_nearest_pop_skips_drained_and_all_drained_is_unrouted():
    assert router.decide("cust-0314", "asia", drained_pops=["sin-1"])["pop"] == "syd-1"
    d = router.decide("cust-0314", "asia", drained_pops=["sin-1", "syd-1", "sfo-1"])
    assert not d["routed"]


def test_router_rejects_unknown_names():
    with pytest.raises(router.RouteError):
        router.decide("cust-9999", "asia")
    with pytest.raises(router.RouteError):
        router.decide("cust-0042", "asia", drained_pops=["../x"])


def test_route_api_labels_deterministic_summary_without_a_model(client):
    body = {"customer": "cust-0007", "geo": "europe"}
    assert client.post("/api/route", json=body).json()["trace"][0]["id"] == "r1"
    n = client.post("/api/route/narrate", json=body).json()
    assert n["source"] == "deterministic" and "[r1]" in n["text"]
    assert client.post("/api/route", json={"customer": "x", "geo": "asia"}).status_code == 422
