import pytest
from fastapi.testclient import TestClient

from checkcall.api import app


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    with TestClient(app) as c:
        yield c


def start(c, load="LD-4821", **body):
    return c.post(f"/api/loads/{load}/call", json=body).json()


def say(c, call, text):
    return c.post(f"/api/calls/{call['id']}/reply", json={"text": text}).json()


def sample(c, load, label):
    row = next(x for x in c.get("/api/loads").json()["loads"] if x["id"] == load)
    return next(r["text"] for r in row["replies"] if r["label"] == label)


@pytest.mark.parametrize("load", ["LD-4821", "LD-5107", "LD-5344", "LD-5620"])
def test_clear_answer_updates_the_load_and_the_shipper(client, load):
    done = say(client, start(client, load), sample(client, load, "Clear answer"))
    assert (done["phase"], done["sent"]) == ("done", 1), done
    row = next(x for x in client.get("/api/loads").json()["loads"] if x["id"] == load)
    assert row["status"] == "On time"


def test_missing_eta_gets_a_follow_up(client):
    call = say(client, start(client), sample(client, "LD-4821", "No ETA"))
    assert call["phase"] == "reply" and "deliver" in call["waiting"]["question"]
    assert say(client, call, sample(client, "LD-4821", "ETA only"))["sent"] == 1


def test_two_non_answers_go_to_a_person_who_cannot_approve_nothing(client):
    call = say(client, say(client, start(client), "Busy."), "Later.")
    assert call["phase"] == "review" and not call["waiting"]["can_approve"]
    assert client.post(f"/api/calls/{call['id']}/review", json={"approve": True}).status_code == 409
    closed = client.post(f"/api/calls/{call['id']}/review", json={"approve": False}).json()
    assert closed["phase"] == "done" and closed["sent"] == 0


@pytest.mark.parametrize("label", ["Impossible ETA", "Wrong load"])
def test_failed_check_waits_for_a_person(client, label):
    call = say(client, start(client), sample(client, "LD-4821", label))
    assert call["phase"] == "review" and call["sent"] == 0
    assert client.post(f"/api/calls/{call['id']}/review", json={"approve": True}).json()["sent"] == 1


def test_retry_resumes_at_the_failed_step_without_calling_again(client):
    call = say(client, start(client, shipper_down=True), sample(client, "LD-4821", "Clear answer"))
    assert (call["phase"], call["failed_step"], call["sent"]) == ("failed", "send_update", 0)
    done = client.post(f"/api/calls/{call['id']}/retry").json()
    assert (done["phase"], done["sent"]) == ("done", 1)
    assert [e["step"] for e in done["trace"]].count("call_carrier") == 1
    assert client.post(f"/api/calls/{call['id']}/retry").status_code == 409


def test_reply_to_a_finished_call_is_refused(client):
    call = say(client, start(client), sample(client, "LD-4821", "Clear answer"))
    assert client.post(f"/api/calls/{call['id']}/reply", json={"text": "again"}).status_code == 409
    client.post("/api/reset")
    assert client.get(f"/api/calls/{call['id']}").status_code == 404
