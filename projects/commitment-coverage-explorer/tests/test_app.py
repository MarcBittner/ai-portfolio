from fastapi.testclient import TestClient

from cce import domain, experiment, explain
from cce.api import app

client = TestClient(app)


def test_health_and_overview():
    assert client.get("/health").json()["ok"] is True
    d = client.get("/api/overview").json()
    assert {m["id"] for m in d["metrics"]} == {"coverage", "utilization", "savings", "esr"}
    assert all(c["ok"] for c in d["checks"])


def test_simulate_math():
    s = domain.simulate(70, 0.3, [100, 50, 200])
    assert s["covered"] == 100 + 50 + 100
    assert s["used"] == 70 + 35 + 70
    assert s["cost"] == 210 + 100
    assert s["savings"] == 350 - 310
    assert domain.simulate(0, 0.3, [10])["coverage"] == 0


def test_recommendation_beats_neighbours_and_stress_lowers_savings():
    for term in domain.TERMS:
        r = domain.recommend(term)
        d = domain.TERMS[term]["discount"]
        h = domain.eligible_hourly()
        best = domain.simulate(r["cph"], d, h)["savings"]
        assert best >= domain.simulate(r["cph"] + 50, d, h)["savings"]
        assert best >= domain.simulate(max(0, r["cph"] - 50), d, h)["savings"]
        assert best > 0
    calm = domain.recommend("3y", 0.0)
    hit = domain.recommend("3y", 0.5)
    sv = lambda r: next(m for m in r["metrics"] if m["id"] == "stress")["value"]  # noqa: E731
    assert float(sv(hit).replace("$", "").replace(",", "")) < float(sv(calm).replace("$", "").replace(",", ""))


def test_checker_rejects_invented_figures_and_template_passes():
    m = domain.all_metrics()["coverage"]
    assert all(c["ok"] for c in explain.check(m, explain.template(m)))
    bad = explain.check(m, f"Coverage is {m['value']}, saving $999,999.00 a month.")
    assert not bad[1]["ok"] and "999,999" in bad[1]["detail"]
    for mm in domain.all_metrics("30d", 0.3).values():
        assert all(c["ok"] for c in explain.check(mm, explain.template(mm))), mm["id"]


def test_explain_without_gateway_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/explain", json={"metric": "savings"}).json()
    assert r["source"] == "template" and "No model gateway" in r["note"]
    assert client.post("/api/explain", json={"metric": "nope"}).status_code == 404


def test_model_draft_with_wrong_number_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(explain, "chat", lambda *a, **k: {"text": "Coverage is 99.9% and saves $1.00.", "tier": "fallback", "label": "small"})
    r = client.post("/api/explain", json={"metric": "coverage"}).json()
    assert r["source"] == "template" and r["rejected"]
    m = domain.all_metrics()["coverage"]
    monkeypatch.setattr(explain, "chat", lambda *a, **k: {"text": f"About {m['value']} of eligible spend is covered.", "tier": "fallback", "label": "small"})
    r = client.post("/api/explain", json={"metric": "coverage"}).json()
    assert r["source"] == "model" and r["tier"] == "fallback"


def test_flag_and_experiment():
    client.post("/api/reset")
    assert experiment.arm("a") == experiment.arm("a")
    client.post("/api/flag", json={"mode": "on"})
    assert client.get("/api/recommend").json()["arm"] == "hint"
    client.post("/api/flag", json={"mode": "experiment"})
    arm = client.post("/api/event", json={"event": "accepted"}).json()["arm"]
    assert client.get("/api/experiment").json()["arms"][arm]["accepted"] == experiment.SEED[arm]["accepted"] + 1
    assert client.post("/api/flag", json={"mode": "x"}).status_code == 422
    assert client.post("/api/event", json={"event": "x"}).status_code == 422
    res = experiment.results()
    assert res["verdict"] and res["hypothesis"]
    client.post("/api/reset")


def test_bad_inputs():
    assert client.get("/api/recommend?term=5y").status_code == 422
    assert client.get("/api/recommend?drop=0.9").status_code == 422
