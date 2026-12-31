from fastapi.testclient import TestClient

from scopecheck.api import app

client = TestClient(app)


def test_the_page_and_the_check_answer():
    assert client.get("/health").json() == {"ok": True}
    assert "Check it against the contract" in client.get("/").text
    assert client.get("/api/start").json()["mails"][1]["id"] == "forecast"
    assert client.get("/api/check?mail=forecast").json()["verdict"] == "out"
    assert client.get("/api/check?mail=forecast&hours=40&take=none").json()["take_out"] == []


def test_bad_input_is_refused():
    assert client.get("/api/check?mail=nobody").status_code == 404
    assert client.get("/api/check?mail=forecast&hours=121").status_code == 422
    assert client.get("/api/check?mail=" + "x" * 40).status_code == 422
