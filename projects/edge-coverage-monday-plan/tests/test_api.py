import json

import pytest
from fastapi.testclient import TestClient

from fieldwatch.main import app

client = TestClient(app)
SAMPLE = client.get("/api/sample").json()


def week(status=200, **change):
    r = client.post("/api/week", json=SAMPLE | change)
    assert r.status_code == status, r.text
    return r.json()


def away(name):
    return [e | {"days": 0} if e["name"] == name else e for e in SAMPLE["team"]]


def test_the_first_screen():
    sites = week()["sites"]
    up = [s for s in sites if s["up"]]
    assert (len(up), len(sites)) == (47, 48)
    assert sum(s["now"] < 0.8 for s in up) == 11


def test_the_plan_against_the_tickets():
    w = week()
    assert w["best"]["lost"] < w["tickets"]["lost"]
    assert w["best"]["broken"] < w["tickets"]["broken"]
    assert sum(r["saved"] for r in w["why"]) == pytest.approx(w["tickets"]["lost"] - w["best"]["lost"])


def test_what_comes_first_changes_the_plan():
    promises, hours = week(first="promises")["best"], week(first="hours")["best"]
    assert promises["broken"] < hours["broken"]
    assert hours["lost"] < promises["lost"]


def test_without_the_eu_engineer_the_frozen_picture_waits():
    w = week(team=away("Nora"))
    assert "frozen:eu-west-1" in w["best"]["left"]
    assert "Lindqvist Papier" in w["customer_notes"]
    assert "no date for the repair" in w["customer_notes"]["Lindqvist Papier"]


def test_the_audit_is_kept_and_its_absent_owner_is_called_out():
    audit = "Evidence for Friday's security audit"
    assert audit not in week()["best"]["stopped"]
    assert week(team=away("Pavel"))["best"]["at_risk"] == {audit: 3}
    assert "nobody to do it" in week(team=away("Pavel"))["team_note"]


def test_the_sample_log_can_be_downloaded_and_sent_back():
    r = client.get("/api/sample-log")
    assert r.headers["cache-control"] == "private, no-store"
    again = week(log=r.text)
    assert again["best"] == week()["best"]


def test_only_healthy_sites_leave_the_week_to_the_planned_work():
    lines = [x for x in client.get("/api/sample-log").text.splitlines() if '"site":"ts-01"' in x]
    w = week(log="\n".join(lines))
    assert w["faults"] == [] and w["best"]["lost"] == 0 and w["best"]["stopped"] == {}


@pytest.mark.parametrize("change, status, says", [
    ({"log": ""}, 422, "at least one line"),
    ({"log": "{}"}, 422, "Line 1"),
    ({"target": 101}, 422, "target"),
    ({"team": [SAMPLE["team"][0], SAMPLE["team"][0]]}, 422, "same name"),
    ({"team": [SAMPLE["team"][0] | {"days": 9}]}, 422, "days"),
])
def test_wrong_input_gets_a_sentence(change, status, says):
    assert says in week(status, **change)["message"]


def test_an_empty_team_fixes_nothing():
    w = week(team=[])
    assert len(w["best"]["left"]) == len(w["faults"])


@pytest.mark.parametrize("people", [2, 3, 8])
@pytest.mark.parametrize("first", ["promises", "hours"])
def test_people_who_can_do_everything_get_a_proven_plan(people, first):
    team = [{"name": f"P{i}", "place": "EU", "skills": ["edge", "cloud", "network"], "days": 5} for i in range(people)]
    w = week(team=team, planned=[], first=first)
    assert w["best"]["proven"] and w["best"]["left"] == {}
    assert w["best"]["lost"] <= w["tickets"]["lost"]


def test_a_huge_body_is_refused():
    r = client.post("/api/week", content=json.dumps(SAMPLE | {"log": "x" * 9_100_000}), headers={"content-type": "application/json"})
    assert r.status_code == 413 and "8 MB" in r.json()["message"]


def test_the_numbers_the_readme_promises():
    w, hours = week(), week(first="hours")
    assert round(w["tickets"]["lost"]) == 2948 and w["tickets"]["broken"] == 3
    assert round(w["best"]["lost"]) == 2607 and w["best"]["broken"] == 2
    assert round(w["best"]["lost"]) - round(hours["best"]["lost"]) == 144 and hours["best"]["broken"] == 3


def test_the_ninth_repair_is_left_out_with_the_true_reason():
    text = client.get("/api/sample-log").text.splitlines()
    good = json.loads(next(x for x in reversed(text) if '"site":"ts-01"' in x))
    # Nine sites stopped at once are nine repairs; the site with the fewest cameras is the ninth.
    lines = [json.dumps(good | {"site": f"s{i}", "cams": 10 + i, "changed_pct": 0, "region": f"r{i}"}) for i in range(9)]
    w = week(log="\n".join(lines))
    assert len(w["faults"]) == 9
    skipped = [f["id"] for f in w["faults"] if "s0" in f["sites"]][0]
    assert "only the 8 repairs" in w["best"]["left"][skipped]
