from fastapi.testclient import TestClient

from loangate.app import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "Test this change" in client.get("/").text


def test_each_choice_shows_its_real_lines():
    start = client.get("/api/start").json()
    assert start["proposed"] == "one_property"
    changed = [line for line in start["files"]["one_property"]["lines"] if line[0] in "+-"]
    assert [line.split() for line in changed] == [["-", "type:", "foreign"], ["+", "type:", "unique"]]
    assert not any(line[0] in "+-" and line.lstrip("+- ") == "" for line in start["files"]["today"]["lines"])
    assert "is_main" in start["files"]["main_property"]["table"]["text"]


def test_a_run_through_the_page_call_and_a_made_up_choice():
    assert client.post("/api/test", json={"change": "one_property"}).json()["verdict"] == "stopped"
    assert client.post("/api/test", json={"change": "main_property"}).json()["verdict"] == "released"
    assert client.post("/api/test", json={"change": "drop table"}).status_code == 422
