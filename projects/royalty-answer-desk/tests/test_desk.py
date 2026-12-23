import pytest
from fastapi.testclient import TestClient

from royaltydesk import agent, db, evals, llm, tools
from royaltydesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.reset()


def ask(question, **context):
    return client.post("/api/ask", json={"question": question, "context": context}).json()


def test_release_check_passes_now_and_catches_both_bad_changes():
    results = {k: client.post("/api/release-check", json={"change": k}).json() for k in evals.CHANGES}
    assert results["current"]["passed"] == results["current"]["total"], results["current"]["cases"]
    assert results["exact_words"]["passed"] < results["current"]["total"]
    assert results["no_reserve"]["passed"] < results["current"]["total"]


def test_recoupment_carries_across_quarters():
    with db.connect() as c:
        nia = next(a for a in tools.roster(c) if a["name"] == "Nia Solstice")
        rows = list(tools.ledger(c, nia).values())
    assert rows[1]["unrecouped_after"] == round(rows[0]["unrecouped_after"] - rows[1]["recouped"], 2)
    assert all(r["payable"] == 0 for r in rows if r["unrecouped_after"] > 0)


def test_follow_up_remembers_the_artist_only_when_it_refers_back():
    first = ask("How much do we owe The Paper Harbors for Q3?")
    again = ask("And for Q2?", artist=first["artist"], intent=first["intent"], period=first["period"])
    assert (again["artist"], again["period"], again["intent"]) == ("The Paper Harbors", "2026-Q2", "payable")
    assert ask("How much do we owe Juniper Lake?", artist=first["artist"])["outcome"] == "refused"


def test_a_model_draft_with_an_invented_figure_is_not_shown():
    with db.connect() as c:
        got = agent.answer(c, "How much do we owe Marlow Vance for Q3?",
                           chat=lambda *_: ("Marlow Vance is owed USD 999,999.00.", "stub"))
    assert got["outcome"] == "draft rejected" and "999,999" not in got["text"] and got["source"] == "Written by code"


def test_instructions_inside_a_document_never_reach_the_model():
    sent = []

    def chat(system, prompt, visitor=""):
        sent.append(prompt)
        return "no", "stub"

    with db.connect() as c:
        got = agent.answer(c, "What does the scanned side letter for Dusty Okafor say?", chat=chat)
    assert got["citations"][0]["flagged"] and sent == []


def test_checks_reject_wrong_wording():
    assert llm.problem("Ann is owed 5.00", "5.00 Ann", "Ann", 5.0) == ""
    assert "name" in llm.problem("owed 5.00", "5.00", "Ann", 5.0)
    assert "left out" in llm.problem("Ann is owed", "5.00", "Ann", 5.0)


def test_payment_needs_a_person_and_holds_are_enforced():
    a = ask("How much do we owe The Paper Harbors for Q3?")
    made = client.post("/api/approvals", json={"artist_id": a["artist_id"], "period": a["period"]})
    assert made.status_code == 201
    assert client.post("/api/approvals", json={"artist_id": a["artist_id"], "period": a["period"]}).status_code == 409
    url = f"/api/approvals/{made.json()['id']}/decide"
    assert client.post(url, json={"approve": True, "reviewer": "Reviewer One"}).json()["status"] == "approved"
    assert client.post(url, json={"approve": False, "reviewer": "Reviewer Two"}).status_code == 409
    held = ask("How much do we owe Kestrel Nine for Q3?")
    assert not held["can_request"]
    assert client.post("/api/approvals", json={"artist_id": held["artist_id"], "period": "2026-Q3"}).status_code == 409
    assert [e["actor"] for e in client.get("/api/desk").json()["audit"]] == ["Reviewer One", "Desk agent"]
