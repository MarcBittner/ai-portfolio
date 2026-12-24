import json
import os
from datetime import date

import pytest
from fastapi.testclient import TestClient

from docket import db, reader
from docket.api import app
from docket.rules import same_person, same_street

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="needs PostgreSQL")
client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.reset()


def read_all():
    return client.post("/api/inbox/read").json()


def file(view, fid):
    return next(f for f in view["files"] if f["id"] == fid)


def test_inbox_clears_clean_files_and_queues_the_rest():
    view = read_all()
    stages = {f["id"]: f["stage"] for f in view["files"]}
    assert stages == {"HF-2041": "Ready to fund", "HF-2042": "Needs review", "HF-2043": "Ready to fund",
                      "HF-2044": "Needs review", "HF-2045": "Needs review", "HF-2046": "Ready to fund",
                      "HF-2047": "Waiting on documents", "HF-2048": "Needs review"}
    assert view["totals"]["received"] == 22 and view["totals"]["auto"] == 18
    assert any("same document, ignored" in e["message"] for e in view["events"])


def test_replacement_letter_clears_the_file():
    read_all()
    new = client.get("/api/docket").json()["replacements"][0]
    after = client.post("/api/documents", json={k: new[k] for k in ("file_id", "kind", "body")}).json()
    assert file(after, "HF-2042")["stage"] == "Ready to fund"


def test_reviewer_can_accept_or_reject():
    view = read_all()
    tax = file(view, "HF-2044")["conditions"][2]["document"]["id"]
    accepted = client.post(f"/api/documents/{tax}/accept", json={"note": "Paid at closing"}).json()
    assert file(accepted, "HF-2044")["stage"] == "Ready to fund"
    rejected = client.post(f"/api/documents/{tax}/reject").json()
    assert file(rejected, "HF-2044")["stage"] == "Waiting on documents"
    assert client.post(f"/api/documents/{tax}/accept", json={"note": "again"}).status_code == 404


def test_rule_preview_lists_affected_files_without_changing_them():
    read_all()
    proposed = {"payoff_buffer_days": 3, "insurance_days": 90, "max_cltv": 75}
    changes = client.post("/api/rules/preview", json=proposed).json()["changes"]
    assert sorted(c["file_id"] for c in changes) == ["HF-2043", "HF-2046"]
    assert file(client.get("/api/docket").json(), "HF-2043")["stage"] == "Ready to fund"
    applied = client.post("/api/rules", json=proposed).json()
    assert file(applied, "HF-2046")["stage"] == "Needs review"


def test_bad_input():
    assert client.post("/api/documents", json={"file_id": "nope", "kind": "tax", "body": "x" * 20}).status_code == 404
    blank = {"file_id": "HF-2047", "kind": "insurance", "body": "an unreadable page"}
    assert file(client.post("/api/documents", json=blank).json(), "HF-2047")["stage"] == "Needs review"
    assert client.get("/health").json()["database"] == "postgresql"


def test_labelled_lines_never_go_to_the_model():
    body = db.tax("Rosa Delgado", "418 Alder Court", 0)
    fields, how, confirm = reader.read("tax", body, chat=lambda *a: pytest.fail("model called"))
    assert fields["amount"] == 0 and how == "Read from labelled lines" and not confirm


def test_model_reading_needs_a_person_and_values_from_the_document():
    body = db.insurance_letter("Ivan Petrov", "24 Aspen Court", date(2027, 8, 1))
    good = {"borrower": "Ivan Petrov", "address": "24 Aspen Court", "amount": None, "date": "2027-08-01"}
    fields, how, confirm = reader.read("insurance", body, chat=lambda *a: (json.dumps(good), "test model"))
    assert fields == good and "test model" in how and confirm
    wrong = good | {"date": "2028-08-01"}
    fields, how, confirm = reader.read("insurance", body, chat=lambda *a: (json.dumps(wrong), "test model"))
    assert fields["date"] is None and "was not in the document" in how and not confirm


def test_a_model_reading_does_not_clear_by_itself(monkeypatch):
    good = {"borrower": "Ivan Petrov", "address": "24 Aspen Court", "amount": None, "date": "2099-01-01"}
    monkeypatch.setattr(reader, "read", lambda kind, body, who="": (
        (good, "proposed", True) if "To whom" in body else (reader.pattern_read(kind, body), "labelled", False)))
    item = file(read_all(), "HF-2048")["conditions"][1]
    assert item["status"] == "review" and [x["label"] for x in item["checks"] if not x["ok"]] == ["Confirmed by a person"]
    after = client.post(f"/api/documents/{item['document']['id']}/accept", json={"note": "Matches the letter"}).json()
    assert file(after, "HF-2048")["stage"] == "Ready to fund"


def test_name_and_address_matching():
    assert same_person("Rosa M. Delgado", "Rosa Delgado") and not same_person("Ana Delgado", "Rosa Delgado")
    assert same_street("33 Birch Ln", "33 Birch Lane") and not same_street("950 Maple Drive", "905 Maple Drive")
