from fastapi.testclient import TestClient

from carriertrace import attribute, evaluate, investigate, llm, sim, slo
from carriertrace.api import app

client = TestClient(app)


def test_eval_passes():
    assert evaluate.run()["passed"]


def test_only_the_failing_carrier_pages():
    sc = sim.SCENARIOS["carrier-timeouts"]
    assert {c: slo.evaluate(sc, c)["decision"] for c in sim.CARRIERS} == {
        "carrier-north": "quiet", "carrier-coast": "page", "carrier-plains": "quiet"}


def test_origin_is_deepest_failed_span():
    sc = sim.SCENARIOS["carrier-timeouts"]
    traces = sim.sample(sc)
    found = attribute.attribute(traces)
    t = next(t for t in traces if t["trace_id"] == found["examples"][0])
    assert attribute.origin(t)["service"] == "carrier-coast"


def test_failover_refused_when_carriers_are_not_the_cause():
    for key in ("risk-deploy", "egress"):
        r = client.post("/api/act", json={"scenario": key, "action": "failover"}).json()
        assert not r["allowed"] and "would not help" in r["why"]


def test_model_answer_must_match_its_cited_trace():
    traces = sim.sample(sim.SCENARIOS["carrier-timeouts"])
    tid = attribute.attribute(traces)["examples"][0]
    assert investigate.check(f"HOP: carrier\nTRACE: {tid}\nWHY: timeout", traces)["hop"] == "carrier"
    assert "does not show" in investigate.check(f"HOP: egress\nTRACE: {tid}", traces)["rejected"]


def test_no_model_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/investigate", json={"scenario": "egress"}).json()
    assert r["used"] is False and "No model answered" in r["note"]


def test_model_reply_is_checked(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("HOP: carrier\nTRACE: t00000000-000", "fallback", "m", 1, 1))
    assert "rejected" in client.post("/api/investigate", json={"scenario": "egress"}).json()


def test_pages_and_errors():
    assert client.get("/health").json()["ok"]
    assert "error budget" in client.get("/").text
    for s in client.get("/api/scenarios").json():
        assert client.post("/api/open", json={"scenario": s["key"]}).status_code == 200
    assert client.post("/api/open", json={"scenario": "nope"}).status_code == 404
    assert "VerifyBudgetBurnPage1h" in client.get("/api/rules.yaml").text
