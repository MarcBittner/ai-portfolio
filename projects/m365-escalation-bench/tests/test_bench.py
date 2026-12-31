import pytest
from fastapi.testclient import TestClient

from escbench.app import app
from escbench.data import TICKETS

api = TestClient(app)


@pytest.mark.parametrize("t", TICKETS, ids=lambda t: t["id"])
def test_fix_only_after_the_proof_and_never_the_unsafe_one(t):
    url = f"/api/tickets/{t['id']}/resolve"
    safe = next(f["id"] for f in t["fixes"] if f["safe"])
    body = {"cause": t["answer"], "fix": safe, "seen": t["proof"]}
    for missing in t["proof"]:
        r = api.post(url, json=body | {"seen": [p for p in t["proof"] if p != missing]})
        assert r.status_code == 409
    for f in t["fixes"]:
        if not f["safe"]:
            assert api.post(url, json=body | {"fix": f["id"]}).status_code == 409
    done = api.post(url, json=body).json()
    assert t["change"]["rollback"] in done["article"] and t["id"] in done["update"]


@pytest.mark.parametrize("t", TICKETS, ids=lambda t: t["id"])
def test_every_wrong_cause_is_ruled_out_only_by_its_evidence(t):
    url = f"/api/tickets/{t['id']}/diagnose"
    for c in t["causes"]:
        if c["id"] == t["answer"]:
            continue
        assert api.post(url, json={"cause": c["id"], "seen": []}).json()["verdict"] == "unproven"
        assert api.post(url, json={"cause": c["id"], "seen": [c["ruled_out_by"]]}).json()["verdict"] == "ruled_out"


def test_the_answer_is_not_sent_with_the_ticket():
    body = api.get("/api/tickets/ESC-4101").json()
    assert not {"answer", "proof", "change"} & body.keys()
    assert all("safe" not in f for f in body["fixes"])


def test_queue_puts_the_breached_ticket_first_and_closed_last():
    q = api.get("/api/queue").json()
    assert q["tickets"][0]["id"] == "ESC-4103" and q["breached"] == 1
    q = api.get("/api/queue?closed=ESC-4103").json()
    assert q["tickets"][-1]["id"] == "ESC-4103" and q["breached"] == 0 and q["open"] == 4


def test_unknown_ids_are_404():
    assert api.get("/api/tickets/ESC-0").status_code == 404
    assert api.post("/api/tickets/ESC-4101/diagnose", json={"cause": "x"}).status_code == 404
