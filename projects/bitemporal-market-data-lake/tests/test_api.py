from fastapi.testclient import TestClient

from btlake import agent, gateway
from btlake.api import app, lake

c = TestClient(app)


def test_health_index_catalog():
    assert c.get("/health").json()["status"] == "ok"
    assert "Bitemporal market-data lake" in c.get("/").text
    cat = c.get("/catalog").json()
    assert [d["agent_readable"] for d in cat["datasets"]] == [True, True, False]


def test_ask_offline_and_denied():
    r = c.post("/ask", json={"question": "What was AURX's close on 2024-05-20, as we knew it on 2024-05-31?"}).json()
    assert r["status"] == "ok" and r["value"] == 100.0 and r["planner"]["source"] == "rules"
    assert [v["visible"] for v in r["versions"]] == [True, False]
    d = c.post("/ask", json={"question": "Show EMBR close on June 4", "role": "agent"}).json()
    assert d["status"] == "denied" and d["table"]["rows"] == []


def test_unparseable_question_abstains():
    r = c.post("/ask", json={"question": "tell me a joke about bonds"}).json()
    assert r["status"] == "abstained" and "Nothing was guessed" in r["answer"]["text"]
    assert c.post("/ask", json={"question": "abc"}).status_code == 422
    assert c.post("/ask", json={"question": "valid question", "role": "root"}).status_code == 422


def test_guided_all_answer_and_eval_does_not_mutate_lake():
    before = lake.fact_count(), len(lake.log)
    for g in c.get("/guided").json():
        r = c.post("/ask", json={"question": g["label"], "role": g["role"]}).json()
        assert r["status"] in ("ok", "denied", "abstained", "not_known"), g
    assert c.get("/eval").json()["passed"] is True
    assert (lake.fact_count(), len(lake.log)) == before
    assert len(c.get("/batches").json()) == 99


def test_model_plan_checked_and_repaired(monkeypatch):
    q = "What was AURX's close on 2024-05-20, as we knew it on 2024-05-31?"
    good = '{"op":"close","security":"AURX","date":"2024-05-20","known_asof":"2024-05-31"}'
    bad = '{"op":"close","security":"AURX","date":"2024-05-20"}'
    narr = {"v": "AURX closed at 100.00."}

    def fake(system, prompt, max_tokens, visitor="", timeout=60.0):
        text = narr["v"] if "FACTS" in prompt else fake.plan
        return {"text": text, "tier": "fallback", "label": "Qwen"}

    monkeypatch.setattr(gateway, "chat", fake)
    fake.plan = good
    r = agent.ask(q, lake, "researcher", "gateway")
    assert r["planner"]["source"] == "model" and r["answer"]["source"] == "model"
    fake.plan = bad
    r = agent.ask(q, lake, "researcher", "gateway")
    assert r["planner"]["source"] == "rules" and "rejected" in r["planner"]["note"]
    assert r["value"] == 100.0
    narr["v"] = "AURX closed at 250.00."
    r = agent.ask(q, lake, "researcher", "gateway")
    assert r["answer"]["source"] == "rules" and "not in the result" in r["answer"]["note"]


def test_gateway_down_falls_back(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: None)
    r = agent.ask("Show AURX close on 2024-05-21", lake, "researcher", "gateway")
    assert r["status"] == "ok" and r["planner"]["source"] == "rules"


def test_too_short_model_sentence_is_dropped(monkeypatch):
    def fake(system, prompt, max_tokens, visitor="", timeout=60.0):
        text = "100.00" if "FACTS" in prompt else (
            '{"op":"close","security":"AURX","date":"2024-05-21"}')
        return {"text": text, "tier": "fallback", "label": "Qwen"}

    monkeypatch.setattr(gateway, "chat", fake)
    r = agent.ask("Show AURX close on 2024-05-21", lake, "researcher", "gateway")
    assert r["answer"]["source"] == "rules" and "too short" in r["answer"]["note"]
