from datetime import date

import pytest
from fastapi.testclient import TestClient

from nightcover.main import app

client = TestClient(app)


@pytest.fixture
def week():
    return client.get("/api/sample").json()["week"]


def plan(week):
    r = client.post("/api/plan", json=week)
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "<title>" in client.get("/").text


def test_the_sample_story(week):
    before = plan(week)
    # Only Ilya can bring the database back, and on its nights (Wednesday, Thursday, Saturday) others are on call.
    assert before["plan"]["missed"] == ["patch-db"]
    assert (sum(c["night"] is not None for c in before["plan"]["changes"].values()), len(week["changes"])) == (5, 8)
    assert "could not bring Customer database back" in before["plan"]["changes"]["patch-db"]["short"]
    move = before["moves"][0]
    assert (move["kind"], move["system"], move["learner"], move["teacher"]) == ("drill", "db", "noor", "ilya")
    week["drills"].append({k: move[k] for k in ("system", "learner", "teacher")})
    after = plan(week)
    assert after["plan"]["missed"] == []
    assert after["plan"]["changes"]["patch-db"]["night"] == 3 and after["plan"]["changes"]["patch-db"]["undo"] == ["noor"]
    assert after["plan"]["changes"]["patch-virt"]["night"] is None


def test_losing_a_person_changes_the_plan(week):
    next(p for p in week["people"] if p["id"] == "sam")["off"] = list(range(7))
    after = plan(week)["plan"]
    assert after["changes"]["patch-web"]["doer"] == "dana"


def test_message_names_doer_and_undo(week):
    text = plan(week)["message"]
    assert "Tuesday: Patch Web portal. Does it: Sam. Can undo it: Sam and Dana." in text
    assert "Does not go this week:" in text and "Depends on one person:" in text


@pytest.mark.parametrize(("path", "value"), [
    (("monday",), "2026-06-16"), (("monday",), "soon"), (("people", 0, "hours"), -1), (("people", 0, "hours"), 5000),
    (("oncall", 0, "first"), "zoe"), (("changes", 0, "system"), "mars"), (("changes", 0, "pin"), 9),
    (("changes", 0, "after"), "nothing"), (("systems", 0, "restore_tested"), "last year"), (("oncall",), []),
    (("people",), []),
])
def test_wrong_input_is_a_422_in_words(week, path, value):
    at = week
    for p in path[:-1]:
        at = at[p]
    at[path[-1]] = value
    r = client.post("/api/plan", json=week)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_changes_that_wait_for_each_other_are_refused(week):
    a, b = week["changes"][:2]
    a["after"], b["after"] = b["id"], a["id"]
    r = client.post("/api/plan", json=week)
    assert r.status_code == 422 and "wait for each other" in r.json()["detail"]


def test_far_dates_and_empty_week_do_not_break(week):
    for monday in ("0001-01-01", "9999-12-27"):
        week["monday"] = monday
        assert client.post("/api/plan", json=week).status_code == 422
    week["monday"], week["changes"] = "2026-06-15", []
    assert plan(week)["plan"]["changes"] == {}


def test_pasted_advisories_become_work(week):
    text = client.get("/api/sample").json()["advisories"]
    r = client.post("/api/advisories", json={"week": week, "text": text}).json()
    assert [a["package"] for a in r["rest"]] == ["cups"]
    new = {c["id"]: c for c in r["week"]["changes"]}
    # Critical: 15 days after 12 June
    assert new["patch-vpn"]["due"] == str(date(2026, 6, 27))
    assert client.post("/api/advisories", json={"week": week, "text": "hello"}).status_code == 422


def test_the_patch_that_has_to_wait_still_has_a_night_before_its_deadline(week):
    move = plan(week)["moves"][0]
    assert move["loses"] == ["patch-virt"] and move["misses"] == [] and "the deadline allows it" in move["why"]


def test_unknown_address_leads_back_to_the_page():
    assert "<title>" in client.get("/nowhere").text
    assert client.get("/api/nowhere").status_code == 404


def test_answers_are_not_cached():
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert client.post("/api/plan", content=b"x" * 500_000).status_code == 413
