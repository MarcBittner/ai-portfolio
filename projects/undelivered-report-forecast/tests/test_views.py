"""What the page is told: the counts, the way back, the one-word change and what it refuses."""

import pytest

from reportforecast import engine, views


@pytest.fixture(scope="module")
def estate():
    return engine.load()


def test_headline_counts_the_deliveries_of_the_run(estate):
    for choice in engine.CHOICES:
        shown = views.check(estate, choice)
        found = engine.work_out(estate, choice)
        assert shown["lost"] == sum(d.state in ("fails", "skipped") for d in found)
        assert shown["unknown"] == sum(d.state == "unknown" for d in found)
        assert shown["lost"] == sum(j["lost"] for j in shown["jobs"])


def test_switching_tonight_stops_files_tonight(estate):
    assert views.check(estate, "tonight")["headline"].endswith("to Partner Cedar.")
    assert "Monday, March 8, 7:00 PM" in views.check(estate, "tonight")["headline"]


def test_way_back_names_its_last_moment(estate):
    step = views.check(estate, "partner")["steps"][0]
    assert step["ways_back"] == [
        'Way back: set alder, dogwood, elm and juniper to "old". Works until Friday, March 19, 7:59 PM New York time; '
        "after that the old certificate has ended and going back stops the files."
    ]
    last = views.check(estate, "partner")["steps"][-1]
    assert last["ways_back"][0].startswith("No way back for birch")


def test_approving_goes_one_step_at_a_time(estate):
    none_yet = views.check(estate, "partner", 0)
    assert none_yet["after_approval"] is None and [s["can_approve"] for s in none_yet["steps"]][:2] == [True, False]
    all_six = views.check(estate, "partner", 6)
    assert all_six["after_approval"]["lost"] == all_six["lost"]


def test_a_bad_plan_cannot_be_approved(estate, monkeypatch):
    monkeypatch.setattr(views.plancheck, "check", lambda plan, partners: ["The plan would destroy it."])
    with pytest.raises(views.Refused):
        views.approve(estate, "partner", 0)


def strings(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [s for item in value for s in strings(item)]
    return [value] if isinstance(value, str) else []


def test_no_internal_id_reaches_the_page(estate):
    for choice in engine.CHOICES:
        text = " ".join(strings(views.check(estate, choice, 0)))
        assert all(word not in text for word in ("cert-0", "p-000", "c-000", "None", "null", "undefined"))
