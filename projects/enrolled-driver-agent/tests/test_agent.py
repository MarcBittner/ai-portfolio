from datetime import date

from fastapi.testclient import TestClient

from enrolled import agent, evals, planner
from enrolled.api import app
from enrolled.guards import check_reply
from enrolled.knowledge import search

DAY = date(2026, 3, 16)


def session(**kw):
    return agent.Session(borrower_id="b1", today=DAY, **kw)


def test_opt_out_is_held_until_identity_then_recorded():
    s = session()
    first = agent.turn(s, "I want to opt out")
    assert not s.opted_out and "noted today" in first["reply"]
    agent.turn(s, "Okafor 76102 4471")
    assert s.opted_out == "OPT-4471-0316"


def test_question_about_cancelling_is_not_a_request():
    assert not planner.is_opt_out("How can I cancel if I want to later?")
    assert planner.is_opt_out("please cancel my policy")


def test_text_stop_does_not_cancel_the_policy():
    s = session(channel="sms")
    agent.turn(s, "STOP")
    assert s.texts_stopped and not s.opted_out


def test_proof_rules():
    s = session(verified=True)
    agent.turn(s, evals.PROOF_BAD)
    assert not s.proof
    agent.turn(s, evals.PROOF_OK)
    assert s.proof == "LS-55120"


def test_release_gate_ships_only_the_current_version():
    current, save_offer, trust_phone = (evals.run(v) for v in agent.VERSIONS)
    assert current["ship"] and not save_offer["ship"] and not trust_phone["ship"]
    assert save_offer["policies_kept"] > current["policies_kept"]


def test_reply_check_rejects_new_numbers_and_advice():
    assert check_reply("It is $99 a month.", "It is $148 a month.")
    assert check_reply("You should keep it.", "facts")
    assert not check_reply("It is $148 a month.", "It is $148 a month.")


def test_model_cannot_override_a_rule(monkeypatch):
    monkeypatch.setattr(planner, "model_call", lambda *a: (planner.Call(tool="get_quotes"), "stub"))
    result = agent.turn(session(verified=True), "How much is my premium?", use_model=True)
    assert result["tool"] == "get_enrollment" and any(s["step"] == "policy rule" for s in result["steps"])


def test_unquoted_tool_name_is_repaired(monkeypatch):
    monkeypatch.setattr(planner, "chat", lambda *a: ('{"tool": get_enrollment, "args": {}}', "stub"))
    assert planner.model_call("when does it start", "v")[0].tool == "get_enrollment"


def test_bad_model_output_falls_back(monkeypatch):
    monkeypatch.setattr(planner, "chat", lambda *a: ('{"tool": "delete_loan"}', "stub"))
    result = agent.turn(session(), "Why was I enrolled when I refinanced?", use_model=True)
    assert result["tool"] == "search_help" and any("schema" in s["detail"] for s in result["steps"])


def test_search_has_no_match_for_unrelated_text():
    assert search("why was I enrolled")[0]["id"] == "H-01"
    assert search("banana bread") == []


def test_api_round_trip():
    client = TestClient(app)
    assert client.get("/health").json() == {"ok": True}
    assert "Enrolled driver agent" in client.get("/").text
    sid = client.post("/api/session", json={"borrower": "b2", "channel": "email"}).json()["session"]
    reply = client.post("/api/message", json={"session": sid, "text": "Why was I enrolled?"}).json()["turn"]["reply"]
    assert reply.startswith("Hello Luis")
    assert len(client.get("/api/evals").json()["runs"]) == 3
    assert client.post("/api/message", json={"session": "nope", "text": "hi"}).status_code == 404
