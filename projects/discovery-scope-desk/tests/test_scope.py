from fastapi.testclient import TestClient

from scopedesk import engine
from scopedesk.main import app
from scopedesk.samples import SAMPLES

client = TestClient(app)
NOTES = SAMPLES["maintenance"]["notes"]


def test_hours_come_from_the_note_and_the_lane_from_the_word():
    r = engine.analyse(NOTES)
    typing = r["tasks"][0]
    assert (typing["line"], typing["hours"], typing["lane"]) == (2, 84.0, "auto")
    lanes = {t["line"]: t["lane"] for t in r["tasks"]}
    assert lanes[5] == "approve" and lanes[6] == "person" and lanes[7] == "approve"
    assert r["chosen"] == sorted(r["suggested"])


def test_a_noun_is_not_read_as_sending_money():
    lanes = {t["line"]: t["lane"] for t in engine.analyse(SAMPLES["wholesale"]["notes"])["tasks"]}
    assert (lanes[2], lanes[3], lanes[4]) == ("auto", "auto", "approve")


def test_a_missing_number_is_asked_not_guessed_and_blocks_approval():
    r = engine.analyse(NOTES, chosen=[7])
    assert next(t for t in r["tasks"] if t["line"] == 7)["hours"] is None
    assert r["blockers"] == ["Line 7: how often a month and how many minutes each?"]
    refused = client.post("/api/approve", json={"notes": NOTES, "chosen": [7], "approver": "Sam"})
    assert refused.status_code == 409
    filled = engine.analyse(NOTES, {"7": {"volume": 100, "minutes": 3}}, chosen=[7])
    assert not filled["blockers"] and filled["hours_saved"] == 4.0


def test_statement_needs_an_approval_of_exactly_this_scope():
    body = {"notes": NOTES, "approver": "Sam"}
    token = client.post("/api/approve", json=body).json()["token"]
    ok = client.post("/api/statement", json={**body, "token": token})
    assert ok.status_code == 200 and "Approved by Sam" in ok.text and "call notes line 2" in ok.text
    for change in ({"chosen": [2]}, {"people": 2}, {"approver": "Kim"}, {"notes": NOTES + "\nMore."}, {"token": "é"}):
        assert client.post("/api/statement", json={**body, "token": token, **change}).status_code == 409, change


def test_every_sample_reads_and_a_person_task_is_never_built():
    for s in SAMPLES.values():
        r = engine.analyse(s["notes"], chosen=list(range(1, 20)))
        assert r["tasks"] and r["days"] > 0
        assert all(t["line"] not in r["chosen"] for t in r["tasks"] if t["lane"] == "person")


def test_bad_input_names_the_field():
    for body, field in (({"notes": "short"}, "notes"), ({"notes": "x" * 7000}, "notes"),
                        ({"notes": NOTES, "people": 9}, "people"),
                        ({"notes": NOTES, "answers": {"2": {"minutes": -1}}}, "answers")):
        r = client.post("/api/analyse", json=body)
        assert r.status_code == 422 and r.json()["detail"].startswith(field), r.text


def test_page_is_served():
    assert "Discovery to scope" in client.get("/").text
    assert client.get("/app.js").status_code == 200
    assert client.get("/main.py").status_code == 404
    assert client.get("/health").json()["samples"] == 3
