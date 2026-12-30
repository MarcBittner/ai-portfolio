from fastapi.testclient import TestClient

from signoff import data, engine, pilot
from signoff.api import app

AGREED = {"revenue": "net", "active customer": "billed", "enterprise": "seats"}
client = TestClient(app)


def test_pilot_passes_only_with_the_signed_off_definitions():
    assert pilot.run(AGREED)["ready"]
    for term, other in (("revenue", "gross"), ("active customer", "crm"), ("enterprise", "crm")):
        run = pilot.run({**AGREED, term: other})
        assert not run["ready"] and any(r["verdict"] == "fail" for r in run["results"]), term


def test_expected_answers_match_the_records_counted_here():
    q4 = [i for i in data.INVOICES if i["month"] >= "2026-10"]
    assert pilot.CASES[0]["expect"] == sum(i["amount"] - i["refunded"] for i in q4)
    assert pilot.CASES[1]["expect"] == len({i["account"] for i in q4})
    big = {a["id"] for a in data.ACCOUNTS if a["seats"] >= 500}
    assert pilot.CASES[2]["expect"] == sum(
        i["amount"] - i["refunded"] for i in q4 if i["month"] == "2026-11" and i["account"] in big)


def test_an_ambiguous_word_is_asked_about_not_guessed():
    r = engine.ask("What was revenue in Q4?", "finance", {})
    assert r["status"] == "needs_definition" and r["missing"] == ["revenue"]


def test_access_is_applied_before_counting():
    rep = engine.ask("revenue by region", "west_rep", AGREED)
    assert [row["name"] for row in rep["table"]] == ["West"]
    assert {i["account"] for i in rep["records"]} <= {"A01", "A02", "A03", "A04"}
    assert engine.ask("top 3 accounts by revenue", "support", AGREED)["status"] == "refused"
    assert engine.ask("revenue in the South", "west_rep", AGREED)["status"] == "refused"


def test_unknown_words_and_two_measures_are_refused():
    assert "churn" in engine.ask("churn forecast", "finance", AGREED)["message"]
    assert engine.ask("revenue excluding refunds", "finance", AGREED)["status"] == "refused"
    assert engine.ask("revenue and open tickets", "finance", AGREED)["status"] == "refused"


def test_endpoints():
    assert client.get("/health").json() == {"ok": True}
    assert "made-up" in client.get("/").text.lower()
    r = client.post("/api/ask", json={"question": "top 3 accounts by revenue", "definitions": AGREED}).json()
    assert [row["name"] for row in r["table"]] == ["Elm Utilities", "Alder Freight", "Ironwood Mining"]
    assert client.post("/api/ask", json={"question": "x", "role": "admin"}).status_code == 422
    assert client.post("/api/pilot", json={"definitions": {}}).json()["ready"] is False
