import csv
import io

import pytest
from fastapi.testclient import TestClient

from clientrules import docx

BASE = ["mail", "review", "transcription", "backup"]


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "state.db"))
    from clientrules.api import app

    return app


def visitor(app):
    client = TestClient(app)
    client.get("/api/state")
    return client


def decide(client, number, choice, **more):
    body = {"number": number, "choice": choice, "name": "R. Reviewer", "reason": "Checked the contract.", **more}
    return client.post("/api/approve", json=body)


def decide_all(client):
    for number, choice in (("2.1", "later"), ("5.3", "later"), ("7.1", "wording")):
        assert decide(client, number, choice, by="2027-04-01").status_code == 200


def test_first_visit_has_no_result_and_check_gives_one(app):
    client = visitor(app)
    assert client.get("/health").status_code == 200
    assert client.get("/api/state").json()["result"] is None
    state = client.post("/api/check", json={"ticked": BASE}).json()
    assert state["result"]["summary"] == {"met": 15, "not_met": 2, "old_proof": 1, "cannot_tell": 0}
    assert state["change"] == ""
    assert state["suppliers_table"][0]["name"] == "Hearing transcription"
    assert "72-hour" in state["start_with"]


def test_a_change_of_suppliers_shows_before_and_now(app):
    client = visitor(app)
    client.post("/api/check", json={"ticked": BASE})
    state = client.post("/api/check", json={"ticked": ["mail", "review", "backup"]}).json()
    assert state["change"] == "Before: 15 met, 2 not met, 1 proof too old. Now: 16 met, 1 not met, 1 proof too old."


def test_accept_is_refused_for_a_rule_that_is_not_met_or_has_old_proof(app):
    client = visitor(app)
    client.post("/api/check", json={"ticked": BASE})
    assert decide(client, "2.1", "accept").status_code == 409
    assert decide(client, "5.3", "accept").status_code == 409
    assert decide(client, "2.2", "later", by="2027-04-01").status_code == 409
    assert decide(client, "2.1", "later").status_code == 422
    assert decide(client, "2.1", "later", by="2026-01-01").status_code == 422
    assert decide(client, "2.1", "wording", name="  ").status_code == 422
    assert decide(client, "2.1", "wording", reason="x" * 301).status_code == 422


def test_approval_falls_when_the_suppliers_change(app):
    client = visitor(app)
    client.post("/api/check", json={"ticked": BASE})
    decide_all(client)
    assert len(client.post("/api/check", json={"ticked": BASE}).json()["approvals"]) == 3
    state = client.post("/api/check", json={"ticked": BASE + ["ai"]}).json()
    assert state["approvals"] == {} and "taken back" in state["notice"]
    assert client.get("/api/answer.docx").status_code == 409


def test_the_answer_and_the_duties_come_only_when_every_open_line_is_decided(app):
    client = visitor(app)
    assert client.get("/api/answer.docx").status_code == 409
    client.post("/api/check", json={"ticked": BASE})
    assert client.get("/api/duties.csv").status_code == 409
    decide_all(client)
    text = "\n".join(docx.read(client.get("/api/answer.docx").content))
    assert "Rule 2.1" in text and "Cannot accept yet, by 1 April 2027" in text and "Accept with this wording" in text
    rows = list(csv.reader(io.StringIO(client.get("/api/duties.csv").text)))
    numbers = [row[0] for row in rows[1:]]
    assert rows[0][:4] == ["Rule", "Duty", "Who", "By when"]
    assert "7.1" in numbers and "2.1" not in numbers and len(numbers) == 16


def test_a_typed_formula_does_not_reach_the_spreadsheet_as_one(app):
    client = visitor(app)
    client.post("/api/check", json={"ticked": BASE})
    decide_all(client)
    decide(client, "7.1", "wording", name="=HYPERLINK(1)")
    assert "'=HYPERLINK(1)" in client.get("/api/duties.csv").text


def test_visitors_do_not_see_each_other_and_reset_restores_the_first_visit(app):
    one, two = visitor(app), visitor(app)
    one.post("/api/check", json={"ticked": ["mail"]})
    assert two.get("/api/state").json()["result"] is None
    assert one.post("/api/reset").json()["result"] is None
    assert one.get("/api/state").json()["ticked"] == BASE


def test_unknown_supplier_is_refused_and_the_clients_file_downloads(app):
    client = visitor(app)
    assert client.post("/api/check", json={"ticked": ["someone"]}).status_code == 422
    assert "Annex A. Short periods" in docx.read(client.get("/client-rules.docx").content)
    assert client.get("/").status_code == 200
