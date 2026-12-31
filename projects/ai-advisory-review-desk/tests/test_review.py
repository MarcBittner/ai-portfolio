import pytest
from fastapi.testclient import TestClient

from advisory import data, engine
from advisory.api import app

client = TestClient(app)


def ask(**kw):
    return client.post("/api/review", json={"client": "pe", **kw})


def by_id(rows):
    return {r["id"]: r for r in rows}


def test_review_of_the_sample_month():
    r = ask().json()
    live = by_id(r["live"])
    assert [live[i]["verdict"] for i in ("deal-summaries", "meeting-notes", "lp-drafts")] == ["expand", "fix", "retire"]
    assert live["deal-summaries"]["net"] == 138 * 95 - 40 * 30
    assert r["totals"]["idle"] == (40 - 34) + (80 - 31) + (15 - 3)
    assert "Retire: Investor letter first drafts." in r["note"]


@pytest.mark.parametrize(("adoption", "realised", "want"), [
    (0.249, 0.399, "retire"), (0.25, 0.39, "fix"), (0.249, 0.40, "fix"), (0.499, 2, "fix"), (0.9, 0.699, "fix"),
    (0.5, 0.7, "keep"), (0.8, 1.0, "expand"), (0.8, 0.999, "keep"),
])
def test_verdict_limits(adoption, realised, want):
    assert engine.verdict(adoption, realised) == want


def test_an_acting_agent_is_blocked_until_it_has_identity_and_approval():
    before = by_id(ask().json()["backlog"])["crm-update"]
    assert (before["slot"], before["gaps"]) == ("blocked", ["identity", "approval"])
    after = by_id(ask(controls={"crm-update": ["policy", "dlp", "logging", "identity", "approval"]}).json()["backlog"])["crm-update"]
    assert (after["slot"], after["gaps"]) == ("this quarter", [])


def test_plan_never_exceeds_the_days_and_zero_days_plans_nothing():
    for key in data.CLIENTS:
        t = ask(client=key).json()["totals"]
        assert t["days_used"] <= t["days"]
    assert not [x for x in ask(days=0).json()["backlog"] if x["slot"] == "this quarter"]


def test_edited_report_changes_the_verdict_and_names_what_was_carried():
    r = ask(usage_csv="use_case,active_users,hours_saved,credits\nlp-drafts,14,50,0\n").json()
    assert by_id(r["live"])["lp-drafts"]["verdict"] == "expand"
    assert r["carried"] == ["Deal room summaries", "Meeting notes and actions"]


@pytest.mark.parametrize(("body", "field"), [
    ({"usage_csv": "name,users\n"}, "usage_csv"),
    ({"usage_csv": "use_case,active_users,hours_saved,credits\nnope,1,1,0"}, "use_case"),
    ({"usage_csv": "use_case,active_users,hours_saved,credits\nlp-drafts,16,1,0"}, "active_users"),
    ({"usage_csv": "use_case,active_users,hours_saved,credits\nlp-drafts,1,-4,0"}, "hours_saved"),
    ({"usage_csv": "use_case,active_users,hours_saved,credits\nlp-drafts,1,²,0"}, "hours_saved"),
    ({"controls": {"crm-update": ["magic"]}}, "controls"),
    ({"client": "zz"}, "client"),
    ({"rate": 0}, "rate"),
    ({"usage_csv": "x" * 4001}, "usage_csv"),
])
def test_wrong_input_names_the_field(body, field):
    r = ask(**body)
    assert r.status_code == 422
    assert r.json()["error"]["field"] == field and r.json()["error"]["message"]


def test_page_and_sample_reports():
    assert "Guided tour" in client.get("/").text
    for c in client.get("/api/clients").json()["clients"]:
        assert ask(client=c["id"], usage_csv=c["sample"]).status_code == 200
