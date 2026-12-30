from fastapi.testclient import TestClient

from askdesk import core
from askdesk.api import app

client = TestClient(app)


def test_a_stored_field_is_answered_by_sql_with_no_tokens():
    r = core.ask("smb", "fernway", "When does this account renew?")
    assert r["route"] == "sql" and r["tokens_in"] == 0 and r["answer"] == "renews in days: 46."


def test_another_segment_is_refused_before_any_search():
    r = core.ask("smb", "vantor", "What concerns did they raise?")
    assert r["refused"] and not r["cited"] and "prompt" not in r and "610" not in str(r)


def test_discount_floor_is_read_only_for_a_manager():
    seller = core.ask("smb", "fernway", "What is our discount floor?")
    assert seller["refused"] and "12" not in seller["answer"]
    assert core.ask("manager", "fernway", "What is our discount floor?")["answer"] == "discount floor: 12."


def test_notes_answer_cites_only_this_accounts_notes():
    r = core.ask("strategic", "vantor", "What concerns did they raise?")
    assert r["cited"] and {c["id"] for c in r["cited"]} <= {"N8", "N9", "N10"} and r["tokens_in"] > 0


def test_nothing_is_written_until_the_exact_proposal_is_approved():
    body = {"role": "strategic", "account": "vantor", "question": "Log a follow-up task on their main concern"}
    r = client.post("/api/ask", json=body).json()
    assert r["proposal"] and "written" not in r["proposal"]
    assert client.post("/api/approve", json={**body, "proposal_id": "nope"}).status_code == 409
    assert client.post("/api/approve", json={**body, "role": "smb", "proposal_id": r["proposal"]["id"]}).status_code == 409
    assert client.post("/api/approve", json={**body, "proposal_id": r["proposal"]["id"]}).json()["written"] is True


def test_routing_misses_are_reported_not_hidden():
    e = core.evaluate()
    assert e["total"] == 16 and e["passed"] == 14
    assert {r["question"] for r in e["rows"] if not r["pass"]} == {"Is anyone unhappy there?", "Can you chase this one for me?"}


def test_sending_everything_to_an_agent_costs_more_than_routing():
    b = core.budget()
    assert 0 < b["routed"] < b["all_agent"]
    assert not core.budget(envelope=1)["within"]
