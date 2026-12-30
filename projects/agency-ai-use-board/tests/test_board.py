import pytest
from fastapi.testclient import TestClient

from aiboard import api, data, rules

client = TestClient(api.app)


def use(uid):
    return next(u for u in data.seed() if u["id"] == uid)


def decide(u, decision, reviewer="R. Sample"):
    return client.post("/api/decide", json={"use": u, "decision": decision, "reviewer": reviewer})


def assess(uses, decisions=None):
    r = client.post("/api/assess", json={"uses": uses, "decisions": decisions or {}})
    assert r.status_code == 200, r.text
    return r.json()


def test_page_and_start():
    assert client.get("/health").json() == {"status": "ok"}
    assert "made up" in client.get("/").text
    assert len(client.get("/api/start").json()["uses"]) == 12


@pytest.mark.parametrize("decision", ["approve", "conditions"])
def test_a_blocker_cannot_be_approved(decision):
    r = decide(use("U07"), decision)
    assert r.status_code == 409 and r.json()["field"] == "decision"


def test_clean_use_is_approved_and_only_approved():
    assert decide(use("U06"), "approve").json()["conditions"] == []
    assert decide(use("U06"), "conditions").status_code == 409


def test_fixing_the_findings_changes_the_recommendation():
    u = use("U01")
    assert rules.recommendation(rules.findings(u)) == "return"
    u.update(privacy_assessed=True, owner=True, platform="cloud-ai")
    assert rules.recommendation(rules.findings(u)) == "conditions"
    r = decide(u, "conditions").json()
    assert r["conditions"] == [f["condition"] for f in rules.findings(u)] and r["conditions"]
    u.update(monitored=True, sso=True, central_logs=True, standard_api=True)
    assert decide(u, "approve").status_code == 200


def test_human_review_is_required_only_where_people_are_affected():
    u = {**use("U06"), "human_review": False}
    assert rules.findings(u) == []
    assert [f["id"] for f in rules.findings({**u, "affects_people": True})] == ["GOV-3"]


def test_unapproved_platform_blocks_only_sensitive_data():
    u = {**use("U06"), "platform": "desktop"}
    assert rules.findings(u)[0]["severity"] == "block"
    assert rules.findings({**u, "data": "public"})[0]["severity"] == "fix"


def test_reviewer_name_required():
    r = decide(use("U06"), "approve", reviewer="  ")
    assert r.status_code == 422 and r.json()["field"] == "reviewer"


@pytest.mark.parametrize("field,value", [("name", "  "), ("office", "Nowhere"), ("data", "secret")])
def test_wrong_input_names_the_field(field, value):
    r = client.post("/api/assess", json={"uses": [{**use("U01"), field: value}]})
    assert r.status_code == 422 and r.json()["field"] == field and field in r.json()["error"]


def test_landscape_counts_and_repeated_work():
    view = assess(data.seed())
    assert view["counts"] == {"uses": 12, "offices": 5, "affects_people": 4, "running_with_blockers": 3}
    top = view["shared"][0]
    assert (top["capability"], top["uses"]) == ("Summarising documents", 4)


def test_brief_follows_the_inventory_and_decisions():
    assert "Appeal file summaries" in assess(data.seed())["brief"]
    text = assess(data.seed(), {"U06": "approve"})["brief"]
    assert "Scanned form intake: Approve" in text
    assert "Nothing running has a blocking problem." in assess([use("U06")])["brief"]
    assert assess([])["counts"]["uses"] == 0


def test_large_body_refused():
    r = client.post("/api/assess", content=b"x" * (api.MAX_BODY + 1), headers={"content-type": "application/json"})
    assert r.status_code == 413
