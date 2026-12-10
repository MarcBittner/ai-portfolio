from fastapi.testclient import TestClient

from l1triage import evaluate, llm, summary
from l1triage.api import app
from l1triage.sim import SCENARIOS
from l1triage.triage import percentile, triage

client = TestClient(app)


def test_percentile():
    assert percentile(list(range(1, 101)), 0.99) == 99


def test_every_scenario_reaches_its_known_cause():
    for key, sc in SCENARIOS.items():
        assert triage(key)["verdict"] == sc.truth, key


def test_replays():
    r = evaluate.run()
    assert r["correct"] == r["runs"]


def test_average_hides_what_p99_shows():
    t = triage("cold")
    assert t["latency"]["mean"] < t["slo_ms"] < t["latency"]["p99"]
    assert t["action"] == "page"


def test_severity_and_routing():
    assert triage("deploy")["severity"] == "SEV1"
    assert triage("firestore")["severity"] == "SEV2"
    assert triage("blip")["pagerduty"] is None
    unsure = triage("unclear")
    assert unsure["fix"] is None and "incident commander" in unsure["route"]


def test_summary_rejects_invented_numbers_and_wrong_cause():
    t = triage("deploy")
    given = summary.facts(t)
    assert "not given" in summary.check("refill-api lost 4821 requests.", t, given)
    assert "different cause" in summary.check("refill-api has Cloud Run cold starts.", t, given)
    assert summary.check("refill-api is failing after a bad new revision.", t, given) == ""


def test_summary_falls_back_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert not llm.configured()
    s = client.post("/api/summary/secret").json()
    assert s["source"] == "template" and "intake-api" in s["text"]


def test_api():
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/").status_code == 200
    assert len(client.get("/api/alerts").json()) == len(SCENARIOS)
    assert client.get("/api/triage/nope").status_code == 404
