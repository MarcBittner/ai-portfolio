import pytest
from fastapi.testclient import TestClient

from platform_ops import actions, agent, cost, evaluate, evidence, narrate, runbooks
from platform_ops.api import app
from platform_ops.telemetry import SCENARIOS, build

GOLD = evaluate.GOLD
client = TestClient(app)


@pytest.mark.parametrize("sc", list(SCENARIOS))
def test_guided_seed_finds_gold_root_cause(sc):
    assert agent.investigate(build(sc, 0))["root_cause"] == GOLD[sc]


def test_generator_is_deterministic():
    assert build("bad-deploy", 2).logs == build("bad-deploy", 2).logs


def test_false_alarm_proposes_no_action():
    assert agent.investigate(build("false-alarm", 0))["action"] is None


def test_every_evidence_id_resolves():
    for sc in SCENARIOS:
        inc = build(sc, 1)
        res = agent.investigate(inc)
        assert res["evidence"]
        for e in res["evidence"] + [r["id"] for r in res["runbooks"]]:
            assert evidence.resolve(inc, e), (sc, e)


def test_unknown_evidence_is_none():
    assert evidence.resolve(build("saturation", 0), "l9999") is None
    assert evidence.resolve(build("saturation", 0), "m:nope") is None


def test_missing_evidence_abstains_instead_of_guessing():
    res = agent.investigate(build("bad-deploy", 6))
    assert res["root_cause"] == "inconclusive" and res["action"] is None


def test_eval_reproduces_and_passes_gate():
    a, b = evaluate.run(), evaluate.run()
    assert a == b and a["passed"] and a["confidently_wrong"] == 0


def test_runbook_search_ranks_relevant_section_first():
    top = runbooks.INDEX.search("clickhouse connection refused replica heartbeat lost", 1)[0]
    assert top["doc"] == "analytics-store-outage"


def test_mutating_action_needs_approval():
    r = client.post("/api/actions", json={"scenario": "bad-deploy", "seed": 0})
    assert r.status_code == 200 and r.json()["status"] == "pending_approval"
    assert r.json()["result"] is None
    aid = r.json()["id"]
    d = client.post(f"/api/actions/{aid}/decide", json={"approve": True}).json()
    assert d["status"] == "executed_simulated"
    assert client.post(f"/api/actions/{aid}/decide", json={"approve": True}).status_code == 409


def test_rejected_action_never_executes():
    aid = client.post("/api/actions", json={"scenario": "saturation", "seed": 0}).json()["id"]
    d = client.post(f"/api/actions/{aid}/decide", json={"approve": False}).json()
    assert d["status"] == "rejected" and d["result"] is None
    assert any(e["event"] == "rejected" and e["action"] == aid for e in actions.audit())


def test_false_alarm_action_refused_over_api():
    assert client.post("/api/actions", json={"scenario": "false-alarm", "seed": 0}).status_code == 409


def test_client_cannot_supply_its_own_action():
    r = client.post("/api/actions", json={"scenario": "saturation", "seed": 0,
                                          "kind": "rollback_deploy"})
    assert r.json()["kind"] == "scale_node_pool"


def test_api_surface():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/scenarios").json()) == 6
    assert client.get("/api/incidents/nope").status_code == 404
    assert client.get("/api/incidents/saturation?seed=1000").status_code == 422
    inv = client.post("/api/incidents/saturation/investigate").json()
    for e in inv["evidence"]:
        assert client.get(f"/api/incidents/saturation/evidence/{e}").status_code == 200
    assert "Platform" in client.get("/").text or client.get("/").status_code == 200


def test_cost_flags_the_two_seeded_anomalies():
    assert set(cost.summary()["flagged"]) == {"delta", "kestrel"}


def test_narration_offline_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = narrate.narrate(agent.investigate(build("saturation", 0)))
    assert n["tier"] == "offline" and "deterministic" in n["label"]


def test_narration_rejects_ids_not_in_evidence(monkeypatch):
    import json

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content":
                "The pool is full according to l9999 and nothing else matters here."}}],
                "x_tier": "free", "model": "m"}).encode()

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(narrate.urllib.request, "urlopen", lambda *a, **k: R())
    n = narrate.narrate(agent.investigate(build("saturation", 0)))
    assert n["tier"] == "offline" and "rejected" in n["label"]


def test_narration_labels_the_tier(monkeypatch):
    import json

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content":
                "The provisioning node pool ran out of CPU so new tenant namespaces queued."}}],
                "x_tier": "fallback", "x_label": "small CPU model", "model": "qwen"}).encode()

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(narrate.urllib.request, "urlopen", lambda *a, **k: R())
    n = narrate.narrate(agent.investigate(build("saturation", 0)))
    assert n["tier"] == "fallback" and n["label"] == "small CPU model"


def test_offline_tier_and_visitor_limit_are_labelled(monkeypatch):
    import io
    import json
    import urllib.error

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "[offline] nothing is reachable at all"}}],
                               "x_tier": "offline"}).encode()

    res = agent.investigate(build("saturation", 0))
    monkeypatch.setattr(narrate.urllib.request, "urlopen", lambda *a, **k: R())
    assert "no model available" in narrate.narrate(res)["label"]

    def limited(*a, **k):
        raise urllib.error.HTTPError("u", 429, "x", {}, io.BytesIO(b'{"error":{"limit":"hourly"}}'))

    monkeypatch.setattr(narrate.urllib.request, "urlopen", limited)
    n = narrate.narrate(res)
    assert n["tier"] == "offline" and "limit" in n["label"]
