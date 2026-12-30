from fastapi.testclient import TestClient

from rundesk import finder
from rundesk.api import app

client = TestClient(app)


def send(sample=0, fault="none", session=""):
    s = client.get("/api/setup").json()["samples"][sample]
    body = {"session": session, "name": s["name"], "email": s["email"], "message": s["message"], "fault": fault}
    out = client.post("/api/submit", json=body)
    assert out.status_code == 200, out.text
    return out.json()


def act(path, out, **more):
    return client.post(path, json={"session": out["session"], "run": out["run"], **more})


def test_order_status_is_sent_and_recorded():
    out = send(0)
    assert out["runs"][0]["status"] == "completed"
    assert out["totals"]["sent"] == 1 and out["contacts"][0]["email"] == "dana@example.com"


def test_refund_waits_for_a_person():
    out = send(1)
    assert out["runs"][0]["status"] == "waiting" and out["totals"]["sent"] == 0
    done = act("/api/decide", out, approve=True).json()
    assert done["totals"]["sent"] == 1
    assert act("/api/decide", out, approve=True).status_code == 409


def test_declined_reply_is_never_sent():
    out = send(1)
    assert act("/api/decide", out, approve=False).json()["totals"]["sent"] == 0


def test_duplicate_delivery_acts_once():
    out = send(0, "duplicate")
    assert out["totals"] | {"runs": 1, "sent": 1, "duplicates": 1} == out["totals"]
    assert out["contacts"][0]["messages"] == 1


def test_rate_limit_is_retried():
    out = send(0, "rate_limit")
    assert out["totals"]["retries"] == 2 and out["totals"]["sent"] == 1


def test_crm_outage_then_replay():
    out = send(0, "crm_down")
    assert out["runs"][0]["status"] == "failed" and out["contacts"] == []
    again = act("/api/replay", out).json()
    assert again["runs"][0]["status"] == "completed" and again["totals"]["sent"] == 1
    assert act("/api/replay", out).status_code == 409


def test_renamed_field_needs_the_mapping_fix():
    out = send(0, "renamed_field")
    assert "email_address" in out["runs"][0]["log"][-1]["text"]
    assert out["runs"][0]["label"] == "Not sorted"
    assert act("/api/replay", out).json()["runs"][0]["status"] == "failed"
    assert act("/api/replay", out, fix_mapping=True).json()["runs"][0]["status"] == "completed"


def test_unclear_message_gets_no_reply():
    out = send(4)
    assert out["runs"][0]["status"] == "needs_person" and out["runs"][0]["reply"] == ""


def test_wrong_input_names_the_field():
    bad = client.post("/api/submit", json={"name": "A", "email": "nope", "message": "where is it"})
    assert bad.status_code == 422 and "email" in str(bad.json()["detail"][0]["loc"])


def test_rank_keeps_judgement_with_people():
    rows = finder.rank(finder.EXAMPLES)
    assert rows[0]["name"] == "Answer 'where is my order'"
    assert rows[-1] | {"advice": "Keep with a person", "saved": 0.0} == rows[-1]
    assert next(r for r in rows if r["name"] == "Approve refunds")["advice"] == "Draft only, a person approves"


def test_pages_answer():
    assert "Automation run desk" in client.get("/").text
    assert "Replay" in client.get("/runbook.txt").text
