from fastapi.testclient import TestClient

from signoff import core, drafter
from signoff.api import app

client = TestClient(app)


def review(**body):
    return client.post("/api/review", json=body).json()


def sign(t, by="R. Okafor"):
    return {t["id"]: {"verdict": "approve", "by": by, "stamp": t["stamp"]}}


def test_only_signed_risks_reach_the_brief():
    first = review()
    assert "Nothing has been signed off" in first["brief"]
    top = first["threats"][0]
    after = review(decisions=sign(top))
    assert top["title"] in after["brief"]
    assert f"Not yet reviewed: {len(first['threats']) - 1}" in after["brief"]


def test_draft_that_contradicts_the_facts_cannot_be_signed():
    drafts = drafter.draft("db", core.facts_with({}), use_model=False)["drafts"]
    t = next(t for t in review(drafts=drafts)["threats"] if t["id"] == "ai:0")
    assert t["status"] == "blocked"
    after = review(drafts=drafts, decisions=sign(t))
    assert next(x for x in after["threats"] if x["id"] == "ai:0")["status"] == "blocked"
    assert t["title"] not in after["brief"]


def test_draft_naming_a_missing_component_is_blocked():
    drafts = drafter.draft("assistant", core.facts_with({}), use_model=False)["drafts"]
    problems = [p for t in review(drafts=drafts)["threats"] for p in t["problems"]]
    assert any("not in the inventory: vector-store" in p for p in problems)


def test_a_changed_fact_voids_the_signature():
    first = review()
    t = next(t for t in first["threats"] if t["id"] == "broken-ownership:api")
    decisions = sign(t)
    drafts = drafter.draft("api", core.facts_with({}), use_model=False)["drafts"]
    ai = next(x for x in review(drafts=drafts)["threats"] if x["id"] == "ai:0")
    decisions.update(sign(ai))
    after = review(drafts=drafts, decisions=decisions, facts={"api": {"rate_limit": True}})
    assert "ai:0" in after["voided"]
    assert ai["title"] not in after["brief"]
    fixed = review(decisions=decisions, facts={"api": {"authz": True}})
    assert all(x["id"] != "broken-ownership:api" for x in fixed["threats"])


def test_signature_needs_a_name_and_the_page_serves():
    t = review()["threats"][0]
    assert review(decisions=sign(t, by=" "))["threats"][0]["status"] == "waiting"
    assert "Guided tour" in client.get("/").text
