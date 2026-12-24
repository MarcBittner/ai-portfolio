import copy

from fastapi.testclient import TestClient

from rightsizing.main import SAMPLE, app

client = TestClient(app)


def test_sample_plans_and_nothing_is_kept_between_calls():
    assert client.get("/health").json() == {"status": "ok"}
    sample = client.get("/api/sample").json()
    first = client.post("/api/plan", json=sample).json()
    changed = copy.deepcopy(sample)
    changed["limits"]["review_hours"] = 0
    assert client.post("/api/plan", json=changed).json()["fingerprint"] != first["fingerprint"]
    assert client.get("/api/sample").json() == sample
    assert client.post("/api/plan", json=sample).json() == first


def test_bad_files_are_refused_in_words():
    d = copy.deepcopy(SAMPLE)
    d["products"][0]["results"][0]["groups"][0]["passed"] = 9999
    r = client.post("/api/plan", json=d)
    assert r.status_code == 422 and "9999 passed is more than 2800 cases" in r.json()["detail"]
    d = copy.deepcopy(SAMPLE)
    d["products"][0]["traffic"]["prompt_p95"] = 10
    assert "shorter than the typical prompt" in client.post("/api/plan", json=d).json()["detail"]
    d = copy.deepcopy(SAMPLE)
    d["products"][1]["setups"][0]["gpu"] = "T9"
    assert "unknown GPU T9" in client.post("/api/plan", json=d).json()["detail"]
    assert client.post("/api/plan", json=[]).status_code == 422
    assert client.post("/api/plan", content=b"{nope", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/plan", content=b"x" * 400_001).status_code == 413


def test_consequences_and_record():
    ok = client.post("/api/consequences", json={"review": SAMPLE, "product": "hardship"})
    assert len(ok.json()) == 5
    assert client.post("/api/consequences", json={"review": SAMPLE, "product": "nope"}).status_code == 404
    assert client.post("/api/record", json=SAMPLE).text.startswith("# Serving decision")


def test_intake_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/intake", json={"text": "We expect 4 requests a second at peak."}).json()
    assert r["source"] == "rules" and r["fields"]["peak_rps"]["value"] == 4
    assert client.post("/api/intake", json={"text": "short"}).status_code == 422


def test_a_dead_model_address_still_answers(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/intake", json={"text": "We expect 4 requests a second at peak."})
    assert r.status_code == 200 and r.json()["source"] == "rules"


def test_a_plan_that_is_not_proven_cheapest_is_not_shown(monkeypatch):
    def slow(*_, **__):
        return type("Result", (), {"status": 1, "x": [1.0]})()

    monkeypatch.setattr("rightsizing.planner.milp", slow)
    r = client.post("/api/plan", json=SAMPLE)
    assert r.status_code == 422 and "too large" in r.json()["detail"]
