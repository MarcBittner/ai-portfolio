import pytest
from fastapi.testclient import TestClient

from regreview import api


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(api, "STORE", api.Store())
    return TestClient(api.app)


def test_health_and_page_open(client):
    assert client.get("/health").json()["status"] == "ok"
    html = client.get("/").text
    assert "Regulatory review copilot" in html and 'id="extract-btn"' in html


def test_docs_report_scan_and_redaction_metadata(client):
    docs = {d["id"]: d for d in client.get("/api/docs").json()}
    assert docs["lab-scan"]["scan"] and docs["lab-scan"]["rotation_corrected"] == 90
    assert docs["lab-scan"]["ocr_repairs"] >= 1
    assert docs["ae-listing"]["redactions"] == {"SSN": 1, "EMAIL": 2, "PHONE": 1}
    assert client.get("/api/docs/nope/pages/1").status_code == 404


def test_extract_finds_terms_and_queues_the_rest(client):
    d = client.post("/api/extract").json()
    assert d["found"] == 9 and d["total"] == 10
    by = {r["term"]: r for r in d["rows"]}
    assert by["Planned sample size"]["answer"] == "180"
    assert by["Pediatric dose"]["status"] == "abstained"
    kinds = {q["kind"] for q in client.get("/api/review").json()}
    assert kinds == {"abstained", "claim"}


def test_ask_abstains_and_queues_once(client):
    for _ in range(2):
        r = client.post("/api/ask", json={"question": "What is the pediatric dose?"}).json()
        assert r["status"] == "abstained" and r["citation"] is None
    assert (
        len([q for q in client.get("/api/review").json() if q["question"] == "What is the pediatric dose?"])
        == 1
    )


def test_ask_validates_input(client):
    assert client.post("/api/ask", json={"question": "x"}).status_code == 422
    assert client.post("/api/ask", json={"question": "ok question?", "engine": "bogus"}).status_code == 422


def test_correction_persists_audits_and_becomes_an_eval_case(client):
    q = client.post(
        "/api/ask", json={"question": "At what temperature is the drug product stored long term?"}
    ).json()
    assert q["status"] == "abstained"
    item = q["queue_id"]
    assert (
        client.post(f"/api/review/{item}/decide", json={"action": "correct", "value": "2-8 C"}).status_code
        == 422
    )
    r = client.post(
        f"/api/review/{item}/decide", json={"action": "correct", "value": "2-8 C", "doc_id": "cmc-stability"}
    ).json()
    assert r["status"] == "corrected" and r["eval_case"]
    assert client.post(f"/api/review/{item}/decide", json={"action": "approve"}).status_code == 409
    assert [x["status"] for x in client.get("/api/review").json() if x["id"] == item] == ["corrected"]
    actions = [a["action"] for a in client.get("/api/audit").json()]
    assert "correct" in actions and "eval-case-added" in actions
    ev = client.get("/api/eval").json()
    assert ev["expert_cases"] == 1
    assert "expert_feedback" in ev["variants"]["baseline"]["report"]["by_type"]
    assert ev["variants"]["baseline"]["gate"]["pass"]


def test_confirming_absence_adds_a_negative_case(client):
    item = client.post("/api/ask", json={"question": "What is the pediatric dose?"}).json()["queue_id"]
    r = client.post(f"/api/review/{item}/decide", json={"action": "approve"}).json()
    assert r["status"] == "approved" and r["eval_case"]


def test_unknown_review_item(client):
    assert client.post("/api/review/999/decide", json={"action": "approve"}).status_code == 404


def test_eval_endpoint_gates_candidates(client):
    v = client.get("/api/eval").json()["variants"]
    assert v["baseline"]["gate"]["pass"] and not v["no-abstain-gate"]["gate"]["pass"]
    assert v["baseline"]["report"]["overall"]["recall"] == 0.955
