import pytest
from fastapi.testclient import TestClient

from it_desk.api import create_app
from it_desk.core import Desk, Refused, redact


def test_offboarding_closes_every_account_and_asks_for_the_manual_ones():
    desk = Desk()
    before = desk.summary()["leaver_accounts"]
    steps = desk.offboard("p4")
    mine = [a for a in desk.accounts.values() if a["person"] == "p4"]
    assert [s for s in steps if not s["done"]], "shared and no-API apps need a person"
    assert all(a["active"] == (a["app"] in ("Marketplace seller", "3PL portal")) for a in mine)
    for a in (a for a in mine if a["active"]):
        with pytest.raises(Refused):
            desk.decide(a["id"], "remove", "  ")
        desk.decide(a["id"], "remove", "Changed the shared password")
    assert desk.summary()["leaver_accounts"] == before - len(mine)


def test_only_a_leaver_can_be_offboarded():
    with pytest.raises(Refused):
        Desk().offboard("p1")


def test_flagged_account_needs_a_reason_and_a_leaver_cannot_be_kept():
    desk = Desk()
    flagged = next(a for a in desk.accounts.values() if desk.flags(a) and desk.people[a["person"]]["status"] == "active")
    leaver = next(a for a in desk.accounts.values() if desk.people[a["person"]]["status"] == "leaving")
    with pytest.raises(Refused):
        desk.decide(flagged["id"], "keep", "")
    with pytest.raises(Refused):
        desk.decide(leaver["id"], "keep", "still needed")
    desk.decide(flagged["id"], "keep", "Approved by Finance lead")


@pytest.mark.parametrize("text,priority,category", [
    ("I clicked a link in an email and typed my password", "P1", "Account takeover"),
    ("My laptop was stolen from my car", "P1", "Lost device"),
    ("Shopify will not load for the whole team", "P2", "System outage"),
    ("New hire starts Monday and needs accounts", "P3", "Onboarding"),
    ("The office printer is jammed", "P4", "Office and hardware"),
])
def test_triage_sets_priority_and_category(text, priority, category):
    ticket = Desk().add_ticket(text)
    assert (ticket["priority"], ticket["category"]) == (priority, category)
    assert ticket["steps"] and ticket["due_hours"] > 0


def test_nothing_private_reaches_the_ai_copy():
    clean, found = redact("Card 4111 1111 1111 1111, mail jo@example.com, password: hunter2! order 1234567890123")
    assert "4111" not in clean and "jo@example.com" not in clean and "hunter2" not in clean
    assert "1234567890123" in clean
    assert found == ["card number", "email address", "password"]


def test_report_follows_the_work():
    desk = Desk()
    assert "Leaver accounts still on: 8" in desk.report()
    desk.offboard("p4")
    assert "Leaver accounts still on: 8" not in desk.report()


def test_api_keeps_each_visitor_apart():
    client = TestClient(create_app())
    assert client.get("/health").json() == {"status": "ok"}
    assert "All data is invented" in client.get("/").text
    a, b = {"X-Visitor": "a"}, {"X-Visitor": "b"}
    assert client.post("/api/offboard/p4", headers=a).status_code == 200
    assert client.get("/api/state", headers=b).json()["summary"]["leaver_accounts"] == 8
    assert client.post("/api/offboard/p1", headers=a).status_code == 409
    assert client.post("/api/access/zz", json={"decision": "keep"}, headers=a).status_code == 404
    assert client.post("/api/tickets", json={"text": "x" * 1001}, headers=a).status_code == 422
    assert client.post("/api/reset", headers=a).json()["summary"]["leaver_accounts"] == 8
