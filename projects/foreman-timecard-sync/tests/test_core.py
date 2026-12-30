from fastapi.testclient import TestClient

from tcard.api import app
from tcard.core import parse, sync

client = TestClient(app)
NOTE = "Ana 8 hours trenching, Ben 6 on pipe and 2 on backfill; Cruz and Dee 7.5 concrete."


def op(i, worker="Ben", code="3000", hours=6.0, base=0):
    return {"id": i, "worker": worker, "code": code, "hours": hours, "base": base}


def test_note_becomes_lines():
    got = parse(NOTE)
    assert got["problems"] == []
    assert [(x["worker"], x["code"], x["hours"]) for x in got["lines"]] == [
        ("Ana", "2100", 8), ("Ben", "3000", 6), ("Ben", "4100", 2), ("Cruz", "3300", 7.5), ("Dee", "3300", 7.5)]


def test_what_is_not_understood_is_listed():
    got = parse("Ana 8 trenching, Raj 8 pipe, Ben pipe, Dee 30 concrete")
    assert [x["worker"] for x in got["lines"]] == ["Ana"]
    assert [p["text"] for p in got["problems"]] == ["Raj 8 pipe", "Ben pipe", "Dee 30 concrete"]


def test_lost_reply_saves_once():
    first = sync([], [op("a")], [])
    again = sync(first["office"], [op("a")], first["applied"])
    assert again["results"][0]["status"] == "duplicate"
    assert again["office"] == first["office"] and again["office"][0]["version"] == 1


def test_office_change_is_a_conflict_not_an_overwrite():
    office = [{"worker": "Ben", "code": "3000", "hours": 5.0, "version": 2}]
    got = sync(office, [op("b", base=1)], [])
    assert got["results"][0]["status"] == "conflict"
    assert got["office"] == office and got["applied"] == []
    kept = sync(office, [op("b", base=2)], [])
    assert kept["office"][0] == {"worker": "Ben", "code": "3000", "hours": 6.0, "version": 3}


def test_day_limit():
    office = [{"worker": "Ben", "code": "4100", "hours": 12.0, "version": 1}]
    assert sync(office, [op("c")], [])["results"][0]["status"] == "refused"


def test_api_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "Show me around" in client.get("/").text
    assert client.post("/api/parse", json={"text": NOTE}).json()["lines"]
    assert client.post("/api/sync", json={"office": [], "ops": [op("d")], "applied": []}).json()["office"]
    bad = client.post("/api/sync", json={"office": [], "ops": [op("e", hours=99)], "applied": []})
    assert bad.status_code == 422 and bad.json()["detail"][0]["loc"][-1] == "hours"
