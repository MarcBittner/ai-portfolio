from fastapi.testclient import TestClient

from behaviorhunt import hunt, narrate
from behaviorhunt.api import app
from behaviorhunt.world import BY_ID, build

client = TestClient(app)


def by_user(result):
    return {f["user"]: f for f in result["findings"]}


def test_world_is_deterministic():
    assert build() == build()


def test_only_the_intrusion_is_a_hunt_lead():
    for key in hunt.HYPOTHESES:
        leads = [f["user"] for f in hunt.run(key)["findings"] if f["verdict"] == "hunt lead"]
        assert leads == ["priya"], key


def test_team_adoption_is_explained_not_alerted():
    dana = by_user(hunt.run("collection"))["dana"]
    assert dana["verdict"] == "explained" and dana["score"] == 0


def test_travel_on_the_usual_device_is_weak():
    assert by_user(hunt.run("location"))["ana"]["verdict"] == "weak"


def test_every_cited_event_exists_and_belongs_to_the_person():
    for f in hunt.run("collection")["findings"]:
        for s in f["signals"]:
            assert s["events"] and all(BY_ID[i].user == f["user"] for i in s["events"])


def test_behavioral_detection_beats_anything_new():
    b = hunt.backtest()
    assert b["behavioral"]["caught"] == 1 and b["behavioral"]["false_alarms"] == 0
    assert b["naive"]["false_alarms"] > 0


def test_accepting_rebaselines():
    assert "priya" not in by_user(hunt.run("collection", frozenset({"priya"})))


def test_graph_marks_new_relationships():
    status = {n["target"]: n["status"] for n in hunt.graph_for("priya")}
    assert status["source-repo"] == "new" and status["ledger"] == "usual"
    assert {n["target"]: n["status"] for n in hunt.graph_for("dana")}["vector-store"] == "team"


def test_model_text_with_invented_evidence_is_rejected():
    f = by_user(hunt.run("collection"))["priya"]
    assert narrate.check("Odd access [E9999].", f)
    assert narrate.check("Odd access.", f)
    assert narrate.check(f"Odd access [{f['signals'][0]['events'][0]}].", f) is None


def test_api_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = {"hypothesis": "a stolen session is collecting data", "user": "priya"}
    assert client.post("/api/hunt", json=body).json()["hypothesis"] == "collection"
    assert client.post("/api/finding", json=body).json()["events"]
    assert client.post("/api/explain", json=body).json()["source"] == "template"
    assert "alert_when_score_at_least" in client.post("/api/detection", json=body).json()["rule"]
    assert client.post("/api/detection", json={**body, "user": "dana"}).status_code == 409
    assert client.post("/api/hunt", json={"hypothesis": "zzz"}).status_code == 422
    assert client.get("/").status_code == 200


def test_offline_tier_echo_is_not_shown_as_a_model_answer(monkeypatch):
    f = by_user(hunt.run("collection"))["priya"]
    echo = {"text": f"[offline] echo [{f['signals'][0]['events'][0]}]", "tier": "offline", "model": "offline"}
    monkeypatch.setattr(narrate.gateway, "chat", lambda *a: echo)
    assert narrate.explain(f)["source"] == "template"
