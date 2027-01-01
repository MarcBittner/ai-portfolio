from fastapi.testclient import TestClient

from changeornew.app import app
from changeornew.world import CHOICES

client = TestClient(app)
BODY = {"case": "2", "rule": CHOICES[1]}


def test_health_page_and_files():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Read this request" in client.get("/").text
    for name in ("intake-flow.json", "rules.csv"):
        assert client.get(f"/files/{name}").status_code == 200
    assert client.get("/files/other.txt").status_code == 404


def test_first_visit_and_the_eight_prepared_requests():
    start = client.get("/api/start").json()
    assert len(start["requests"]) == 8 and start["first_choice"] == CHOICES[1]


def test_read_then_open_then_press_again():
    seen = client.post("/api/read", json=BODY).json()
    assert seen["can_open"] and seen["sent"] == [] and seen["counts"]["all"]["requests"] == 96
    assert client.post("/api/open", json=BODY).status_code == 409
    opened = client.post("/api/open", json=BODY | {"confirmed": True}).json()
    assert opened["opened"].startswith("WF-") and len(opened["sent"]) == 1
    again = client.post("/api/open", json=BODY | {"confirmed": True} | opened["row"]).json()
    assert again["sent"] == [] and "Already opened" in again["headline"]


def test_a_request_with_a_missing_answer_cannot_be_opened():
    reply = client.post("/api/open", json={"case": "1", "rule": CHOICES[1], "confirmed": True})
    assert reply.status_code == 409


def test_only_prepared_requests_and_known_rules():
    assert client.post("/api/read", json={"case": "9", "rule": CHOICES[0]}).status_code == 422
    assert client.post("/api/read", json={"case": "1", "rule": "x" * 500}).status_code == 422
    assert client.post("/api/read", json={"case": "3", "rule": CHOICES[1], "company": "Nobody"}).status_code == 422


def test_every_prepared_request_reads_without_empty_words():
    for case in "12345678":
        for choice in CHOICES:
            seen = client.post("/api/read", json={"case": case, "rule": choice}).json()
            words = " ".join([seen["headline"], seen["reply"]] + [f["value"] + f["source"] for f in seen["fields"]])
            assert seen["headline"] and "None" not in words and "null" not in words
