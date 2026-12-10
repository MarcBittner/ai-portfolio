from fastapi.testclient import TestClient

from dispex import api, data, evals, explain, llm, rules


def cases():
    return {c["clinician"]: c for c in rules.cases(data.connect())}


def test_rules_flag_the_planted_patterns_and_nothing_else():
    flagged = {k: set(v["rules"]) for k, v in cases().items() if v["rules"]}
    assert flagged == {
        "RN-114": {"unaccounted"},
        "RN-209": {"override"},
        "RN-307": {"late_waste"},
        "RN-212": {"unaccounted", "after_discharge"},
    }


def test_volume_alone_does_not_flag():
    busy = cases()["RN-117"]
    assert busy["dispenses"] > 2 * busy["peer_dispenses"] - 5
    assert busy["rules"] == []


def failed(text, case):
    return {c["name"] for c in explain.check(text, case)["checks"] if not c["ok"]}


def test_checker():
    c = cases()["RN-114"]
    good = explain.template(c)
    assert failed(good, c) == set()
    assert failed(good.replace("7 doses", "seven doses"), c) == set()
    assert "grounded" in failed(good.replace("7 doses", "17 doses"), c)
    assert "grounded" in failed(good + f" That is {c['dispenses']}% of the total.", c)
    assert failed(good + " This looks like theft.", c) == {"neutral"}
    assert "subject" in failed(good + " Compare RN-115.", c)


def test_eval_gate():
    res = evals.run()
    assert res["passed"], res["rows"]


def test_api_falls_back_when_model_invents_a_number(monkeypatch):
    client = TestClient(api.create_app())
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {
        "text": "RN-114 has 40 missing doses.", "tier": "test", "label": ""})
    r = client.post("/api/cases/RN-114/explain", json={"narrator": "model"}).json()
    assert r["source"] == "template" and r["rejected"].startswith("RN-114")
    assert client.get("/api/metrics").json()["counts"]["rejected: grounded"] == 1


def test_api_without_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client = TestClient(api.create_app())
    assert client.get("/health").json()["status"] == "ok"
    r = client.post("/api/cases/RN-114/explain", json={"narrator": "model"}).json()
    assert r["source"] == "template" and "unavailable" in r["note"]
    assert client.post("/api/cases/RN-117/explain", json={}).status_code == 409
    assert client.post("/api/cases/RN-114/decide",
                       json={"decision": "investigate", "reason": "pull the records"}).status_code == 200
    assert client.get("/api/audit").json()[0]["action"] == "reviewer: investigate"
