"""The button, the choice of way, the yes on the page, reset, and two visitors."""
import pytest
from fastapi.testclient import TestClient

from claimweb.app import app

A, B = {"X-Visitor": "a" * 20}, {"X-Visitor": "b" * 20}


@pytest.fixture
def client():
    with TestClient(app) as c:
        c.post("/api/reset", headers=A)
        c.post("/api/reset", headers=B)
        yield c


def check(client, who=A, claim="C01", way="chapters-and-program"):
    r = client.post("/api/check", json={"claim": claim, "way": way}, headers=who)
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_first_screen(client):
    assert client.get("/health").status_code == 200
    page = client.get("/").text
    assert "Claude checks an expense claim. A manager says yes before money moves." in page and "Check this claim" in page


def test_the_button_checks_against_the_live_server(client):
    out = check(client)
    assert out["ok"] and "Nothing is paid yet" in out["sheet"] and out["payable_usd"] > 0
    assert out["under"].startswith("All 16 claims, this way:")
    assert out["how"]["tools"] and out["how"]["files"]


def test_yes_pays_once_and_only_for_this_visitor(client):
    first = check(client)
    check(client, B)
    r = client.post("/api/yes", json={"claim": "C01", "manager": "Priya Nair"}, headers=A)
    assert r.status_code == 200 and f"Paid: ${first['payable_usd']:.2f}" in r.json()["sheet"]
    assert "Nothing is paid yet" in check(client, B)["sheet"]
    again = client.post("/api/yes", json={"claim": "C01", "manager": "Priya Nair"}, headers=A)
    assert again.json()["paid"]["already_paid"]


def test_yes_before_checking_is_refused(client):
    r = client.post("/api/yes", json={"claim": "C01", "manager": "Priya Nair"}, headers=A)
    assert r.status_code == 409


def test_own_claim_of_the_manager(client):
    assert check(client, claim="C11")["approver"] == "Tom Okafor"
    assert client.post("/api/yes", json={"claim": "C11", "manager": "Priya Nair"}, headers=A).status_code == 409


def test_a_live_result_that_differs_shows_no_decision(client, monkeypatch):
    from claimserver.core import Store
    real = Store.exchange_rate
    monkeypatch.setattr(Store, "exchange_rate", lambda self, c, d: {**real(self, c, d), "usd_per_unit": 9.9})
    out = check(client, claim="C06")
    assert not out["ok"] and "differs" in out["sheet"] and "Nothing is paid yet" not in out["sheet"]


def test_instructions_log_zip_and_bad_input(client):
    assert "SKILL.md" in client.get("/api/instructions?way=chapters").json()["files"]
    assert client.get("/api/log?claim=C01&way=chapters").json()["tool_calls"]
    assert client.get("/plugin.zip").headers["content-type"] == "application/zip"
    assert client.post("/api/check", json={"claim": "C99", "way": "chapters"}, headers=A).status_code == 422
    assert client.post("/api/check", json={"claim": "C01", "way": "x" * 500}, headers=A).status_code == 422


def test_reset_brings_back_the_first_visit(client):
    check(client)
    client.post("/api/yes", json={"claim": "C01", "manager": "Priya Nair"}, headers=A)
    client.post("/api/reset", headers=A)
    assert "Nothing is paid yet" in check(client)["sheet"]
