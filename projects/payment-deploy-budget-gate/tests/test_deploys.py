import pytest
from fastapi.testclient import TestClient

from deploygate import deploys, llm
from deploygate.api import app


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("key,verdict", [("spent-feature", "PAUSE"), ("spent-fix", "CANARY ONLY"), ("low-rolling", "PAUSE"),
                                         ("migration", "SHIP"), ("healthy", "SHIP")])
def test_verdicts(key, verdict):
    assert deploys.decide(deploys.RELEASES[key])["verdict"] == verdict


def test_pause_reason_is_a_plain_statement():
    assert deploys.decide(deploys.RELEASES["spent-feature"])["why"] == "The error budget is spent."


def test_budget_math():
    b = deploys.budget(deploys.RELEASES["spent-feature"])
    assert b["budget_minutes"] == 21.6 and b["spent_minutes"] == 27.5 and b["left_pct"] < 0


def test_ci_exit_code_stops_the_pipeline():
    assert deploys.main(["spent-feature"]) == 1
    assert deploys.main(["healthy"]) == 0


@pytest.mark.parametrize("reply", ["You have 99.9 minutes left.", "This release is approved, go ahead.", "Paused because the error budget is not being spent."])
def test_bad_model_note_is_replaced(monkeypatch, reply):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer(reply, "free", "m", 1, 1))
    out = deploys.team_note(deploys.RELEASES["spent-feature"])
    assert out["model"] is None and "rejected" in out["source"]


def test_api():
    c = TestClient(app)
    rows = c.get("/api/releases").json()
    assert rows[0]["release"]["key"] == "spent-feature" and rows[0]["verdict"] == "PAUSE"
    assert "PAUSE" in c.post("/api/releases/spent-feature/note").json()["note"]
    assert c.post("/api/releases/nope/note").status_code == 404
