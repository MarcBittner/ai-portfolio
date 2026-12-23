from fastapi.testclient import TestClient

from advisorygate import assist, gate
from advisorygate.api import app
from advisorygate.design import LLM, PLATFORM, WORKFLOWS, recommend

client = TestClient(app)


def test_client_facing_text_always_gets_a_person():
    for steps in WORKFLOWS.values():
        for s in steps:
            if s["client_facing"] and s["free_text"]:
                assert recommend(s)["choice"] == LLM and recommend(s)["human_review"]


def test_platform_feature_loses_to_review_when_the_client_reads_it():
    step = dict(WORKFLOWS["Annual client review"][3])
    assert recommend(step)["choice"] == PLATFORM
    assert recommend({**step, "client_facing": True})["choice"] == LLM


def test_gate_ships_with_controls_on():
    out = gate.run()
    assert out["verdict"] == "Ship", out


def test_each_control_is_load_bearing():
    for control in ("permissions", "screen", "checks"):
        assert gate.run({control: False})["verdict"] == "Hold", control


def test_model_draft_that_passes_checks_is_used():
    reply = "Dear Alder household, equity is 9.7 points above its 55% target."
    out = assist.brief("Advisor North", "Alder", chat=lambda p, v: (reply, "test model"))
    assert out["text"] == reply and out["source"] == "test model"


def test_model_failure_falls_back_to_the_template():
    def down(prompt, visitor):
        raise OSError("down")

    out = assist.brief("Advisor North", "Alder", chat=down)
    assert out["source"] == "Firm template (no model)" and "9.7 points" in out["text"]


def test_api(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json() == {"ok": True}
    assert "refused" in client.post("/api/brief", json={"user": "Operations", "household": "Alder"}).json()
    assert client.post("/api/approve", json={"user": "Advisor South", "household": "Alder"}).status_code == 403
    assert client.post("/api/approve", json={"user": "Advisor North", "household": "Alder"}).status_code == 200
    assert client.post("/api/brief", json={"user": "x", "household": "Alder"}).status_code == 404
    assert client.get("/").status_code == 200
