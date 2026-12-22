import pytest
from fastapi.testclient import TestClient

from allergy_pipeline import aws, sample
from allergy_pipeline.api import app
from allergy_pipeline.catalog import ige_class
from allergy_pipeline.messages import Rejected, parse


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def chart(client, mrn):
    return {r["allergen"]: r for r in client.get(f"/api/patients/{mrn}").json()["results"]}


@pytest.mark.parametrize("value,expected", [(0.34, 0), (0.35, 1), (0.70, 2), (3.5, 3), (17.5, 4), (50, 5), (100, 6)])
def test_ige_class_edges(value, expected):
    assert ige_class(value) == expected


def test_hl7_and_fhir_give_the_same_shape():
    a = parse(sample.hl7("A", "MRN-1001", "2026-12-18", [("f13", 1.5)]))
    b = parse(sample.fhir("A", "MRN-1001", "2026-12-18", [("f13", 1.5)]))
    assert (a.mrn, a.birth_date, a.collected, a.results) == (b.mrn, b.birth_date, b.collected, b.results)


@pytest.mark.parametrize("text", ["hello", "{}", "MSH|^~\\&|x\nPID|1", "[1]"])
def test_unreadable_messages_are_rejected(text):
    with pytest.raises(Rejected):
        parse(text)


def test_batch_files_holds_and_deduplicates(client):
    state = client.post("/api/demo/batch").json()
    statuses = [m["status"] for m in state["messages"][2:]]
    assert statuses == ["stored", "stored", "duplicate", "dead-letter", "dead-letter", "stored"]
    assert state["dead_letter_depth"] == 2
    peanut = chart(client, "MRN-1001")["Peanut"]
    assert (peanut["value"], peanut["previous"], peanut["ige_class"], peanut["review"]) == (19.6, 4.1, 4, True)
    assert "Walnut" not in chart(client, "MRN-1001")


def test_confirming_a_code_replays_only_that_message(client):
    client.post("/api/demo/batch")
    after = client.post("/api/mappings", json={"code": "f256"}).json()
    assert after["replayed"] == 1
    assert after["dead_letter_depth"] == 1
    assert chart(client, "MRN-1001")["Walnut"]["value"] == 1.8


def test_wrong_birth_date_is_never_filed(client):
    state = client.post("/api/demo/batch").json()
    held = [m for m in state["messages"] if "date of birth" in m["detail"]]
    assert len(held) == 1
    assert "Shrimp" in chart(client, "MRN-1003")
    assert all(r["message_id"] != "LAB-1004" for r in chart(client, "MRN-1003").values())


def test_raw_message_is_stored_and_queue_carries_no_patient_data(client):
    body = sample.hl7("LAB-9", "MRN-1001", "2026-12-19", [("f2", 0.5)])
    key = client.post("/api/lab-results", content=body).json()["key"]
    assert aws.client("s3").get_object(Bucket=aws.BUCKET, Key=key)["Body"].read().decode() == body
    assert chart(client, "MRN-1001")["Cow's milk"]["value"] == 0.5


def test_answers_cite_sources_or_refuse(client):
    answer = client.post("/api/patients/MRN-1001/ask", json={"question": "Any reaction to peanut?"}).json()
    assert answer["found"]
    assert any("Hives" in p["text"] and p["source"].startswith("clinic note") for p in answer["passages"])
    refused = client.post("/api/patients/MRN-1001/ask", json={"question": "penicillin history?"}).json()
    assert not refused["found"] and not refused["passages"]


def test_another_patients_records_are_never_retrieved(client):
    answer = client.post("/api/patients/MRN-1002/ask", json={"question": "peanut hives shrimp"}).json()
    assert not answer["found"]


def test_bad_input(client):
    assert client.post("/api/lab-results", content="").status_code == 400
    assert client.post("/api/lab-results", content="x" * 70000).status_code == 413
    assert client.post("/api/mappings", json={"code": "zz"}).status_code == 422
    assert client.get("/api/patients/MRN-0").status_code == 404
