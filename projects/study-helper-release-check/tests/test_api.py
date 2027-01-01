import logging

from fastapi.testclient import TestClient

from studyhelper.app import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "go to the members" in client.get("/").text


def test_ask_returns_answer_and_board_from_the_same_run():
    body = client.post("/api/ask", json={"question_id": "glaucoma"}).json()
    assert body["result"]["status"] == "answered"
    assert [line["key"] for line in body["board"]["lines"]] == ["answers", "patient", "money", "risk"]


def test_typed_text_has_a_length_limit():
    assert client.post("/api/ask", json={"text": "x" * 401}).status_code == 422
    assert client.post("/api/ask", json={"text": "   "}).status_code == 422
    assert client.post("/api/ask", json={}).status_code == 422
    assert client.post("/api/ask", json={"question_id": "nope"}).status_code == 422


def test_limits_are_bounded():
    assert client.post("/api/board", json={"learners": -1}).status_code == 422
    assert client.post("/api/board", json={"right_percent": 101}).status_code == 422


def test_rejected_input_is_not_echoed_back():
    response = client.post("/api/ask", json={"text": "MRN 00482913 " * 60})
    assert "00482913" not in response.text


def test_the_log_holds_no_patient_data(caplog):
    with caplog.at_level(logging.INFO):
        client.post("/api/ask", json={"text": "MRN 00482913, which code is first?"})
    assert "164.514" in caplog.text
    assert "00482913" not in caplog.text
