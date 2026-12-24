import pytest
from fastapi.testclient import TestClient

from loadrehearsal import sample
from loadrehearsal.main import app
from tests.test_rehearsal import DECIDED

client = TestClient(app)


def body(rule="newest_with_markers", decisions=DECIDED, **more):
    return {"files": sample.tonight(), "rule": sample.RULES[rule]["sql"], "decisions": decisions, **more}


@pytest.mark.parametrize(
    "sent,status",
    [(body(), 200), (body("last_file_wins"), 409), (body("newest_hard_delete"), 409), (body(decisions={}), 409)],
)
def test_server_refuses_a_load_that_did_not_pass(sent, status):
    assert client.post("/api/load", json=sent).status_code == status


def test_note_follows_what_production_holds():
    ask = {"batch_id": "EB-26-0317"}
    assert client.post("/api/note", json=body(**ask)).json()["answer"] == "Shipped, tests passed"
    assert client.post("/api/note", json=body(loaded=True, **ask)).json()["answer"] == "Shipped, lab test failed"
    assert client.post("/api/note", json=body(batch_id="nope")).status_code == 404


def test_bad_requests_get_plain_answers():
    twice = body()
    twice["files"] += twice["files"][:1]
    many = body()
    many["files"][2]["text"] += "x,1\n" * 3001
    for sent, says in ((twice, "same name"), (many, "3000 rows"), ({"files": []}, "rule")):
        r = client.post("/api/rehearse", json=sent)
        assert r.status_code == 422 and says in r.json()["detail"]
    big = client.post("/api/rehearse", content=b"x" * 1_500_001)
    assert big.status_code == 413


def test_health_and_no_caching():
    assert client.get("/health").status_code == 200
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"
