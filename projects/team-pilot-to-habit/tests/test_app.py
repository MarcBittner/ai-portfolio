import io
import json

import pytest
from fastapi.testclient import TestClient

from teampilot import engine, intake
from teampilot.app import app
from teampilot.data import FLOWS

client = TestClient(app)
ALL_AGENT = {"read": "agent", "decide": "agent", "write": "agent"}


@pytest.mark.parametrize("key", list(FLOWS))
def test_agent_alone_is_refused_and_guarded_design_passes(key):
    bare = engine.run(key, ALL_AGENT)
    assert bare["wrong"] > 0 and not bare["go"]
    safe = engine.run(key, engine.SUGGESTED)
    assert safe["wrong"] == 0 and safe["go"] and safe["hours_saved_month"] > 0


def test_all_by_hand_saves_nothing():
    result = engine.run("invoices", {"read": "person", "decide": "person", "write": "person"})
    assert result["wrong"] == 0 and result["hours_saved_month"] == 0 and not result["go"]


def test_a_rule_stops_only_what_it_knows():
    modes = {"read": "rule", "decide": "agent", "write": "agent"}
    rows = {r["id"]: r for r in engine.run("invoices", modes)["rows"]}
    assert rows["I-203"]["outcome"] == "handed"
    assert rows["I-204"]["outcome"] == "wrong"


def test_adoption_opens_only_after_a_go():
    assert client.post("/api/adoption", json={"flow": "proposals", "modes": ALL_AGENT}).status_code == 409
    body = client.post("/api/adoption", json={"flow": "proposals", "modes": engine.SUGGESTED}).json()
    assert body["recurring"] == 2 and body["measured_hours_month"] <= body["planned_hours_month"]


def test_own_case_over_the_limit_is_stopped(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = client.post("/api/case", json={"flow": "invoices", "modes": engine.SUGGESTED,
                                          "text": "Order PO-9, 8,200.00, price changed"}).json()
    assert body["flaws"] == ["limit"] and body["result"]["outcome"] == "handed"


def test_bad_input_names_the_field():
    assert client.post("/api/run", json={"flow": "x", "modes": ALL_AGENT}).json()["detail"].startswith("flow")
    r = client.post("/api/run", json={"flow": "invoices", "modes": {"read": "agent"}})
    assert r.status_code == 422 and r.json()["detail"].startswith("modes")
    assert client.get("/").status_code == 200 and client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize(("content", "expected"), [
    ({"flaws": ["messy"]}, ["messy"]), ({"flaws": ["delete_all"]}, None), ("not json", None)])
def test_model_reply_is_checked(monkeypatch, content, expected):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid/v1")
    text = content if isinstance(content, str) else json.dumps(content)
    reply = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
    assert intake.by_model(FLOWS["invoices"], "x", lambda r, timeout: io.BytesIO(reply)) == expected
