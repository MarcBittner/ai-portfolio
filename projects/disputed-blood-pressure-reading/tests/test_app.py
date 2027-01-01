"""The held reading through the whole path: API, FHIR versions, dbt, and what each reader sees."""

import copy
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from heldreading import pairs, practice, story, warehouse
from heldreading.app import app

HER = {"patient": "marisol-vance"}
SRC = Path(__file__).parents[1] / "src" / "heldreading"


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def held(view):
    return [line for line in view["lines"] if line["held"]]


def answer(client, value, patient="marisol-vance"):
    return client.post("/api/answer", json={"patient": patient, "answer": value})


def controlled(view):
    return [int(n) for n in re.findall(r"\d+", view["quality"])]


def test_first_build_holds_the_reading_and_the_number_is_a_range(client):
    view = client.post("/api/build", json=HER).json()
    assert view["headline"] == (
        "One of 11 values is held back: the two records of the December 18 reading say 128/82 and 182/82."
    )
    assert held(view)[0]["value"] == ""
    low, high, total, waits = controlled(view)
    assert (high - low, total, waits) == (1, 96, 1)
    assert view["may_count"].startswith("Not yet")
    assert "Measure today." in view["doctor"]["alerts"][0]


def test_each_answer_moves_three_places(client):
    before = controlled(client.post("/api/build", json=HER).json())
    for value, count, shown in (("practice", before[1], "128/82"), ("outside", before[0], "182/82")):
        client.post("/api/reset")
        view = answer(client, value).json()
        assert not held(view)
        assert view["lines"][0]["value"] == shown
        assert shown in view["doctor"]["latest"]
        assert controlled(view)[0] == count
        assert "three places changed" in view["moved"]
        assert "entered in error" in view["log"][0] and "Version 1 is kept" in view["log"][0]


def test_an_answer_about_an_older_reading_does_not_claim_to_move_the_number(client):
    noor = {"patient": "noor-haddad"}
    before = client.post("/api/build", json=noor).json()
    after = answer(client, "outside", "noor-haddad").json()
    assert after["quality"] == before["quality"]
    assert after["moved"].startswith("One answer, two places changed")


def test_measure_again_gives_no_value_to_anybody(client):
    before = client.post("/api/build", json=HER).json()
    view = answer(client, "unknown").json()
    assert view["quality"] == before["quality"]
    assert held(view)[0]["note"].endswith("measures again")
    assert "Measure today." in view["doctor"]["alerts"][0]


def test_undo_puts_the_question_back_and_keeps_every_version(client):
    before = client.post("/api/build", json=HER).json()
    answer(client, "outside")
    view = answer(client, "undo").json()
    assert (view["headline"], view["quality"]) == (before["headline"], before["quality"])
    resources, task, log = practice.apply("marisol-vance", ["outside", "undo"])
    versions = [
        r["meta"]["versionId"]
        for r in resources
        if r["resourceType"] == "Observation" and r["id"] == "marisol-vance-practice-1"
    ]
    assert versions == ["1", "2", "3"]
    assert task["status"] == "requested" and task["owner"]["display"] == story.NURSE
    assert len(log) == 2
    assert sum(r["resourceType"] == "Provenance" and "entity" in r for r in resources) == 2


def test_answers_that_do_not_fit_are_refused(client):
    assert answer(client, "undo").status_code == 409
    assert answer(client, "practice").status_code == 200
    assert answer(client, "outside").status_code == 409
    assert answer(client, "practice", "hana-okabe").status_code == 409
    assert answer(client, "delete everything").status_code == 422
    assert client.post("/api/build", json={"patient": "patient-1"}).status_code == 422


def test_two_visitors_do_not_see_each_other(client):
    with TestClient(app) as other:
        answer(client, "practice")
        assert held(other.post("/api/build", json=HER).json())
        assert not held(client.post("/api/build", json=HER).json())


def test_the_file_for_the_health_plan_reads_the_same_model(client):
    assert client.get("/api/report.csv").text.splitlines()[1].split(",")[-3:] == ["67", "68", "1"]
    answer(client, "practice")
    assert client.get("/api/report.csv").text.splitlines()[1].split(",")[-3:] == ["68", "68", "0"]


def test_emergency_and_withdrawn_readings_stay_out_of_the_number(client):
    view = client.post("/api/build", json={"patient": "keisha-bramwell"}).json()
    assert any(line["source"] == "Emergency visit" for line in view["lines"])
    assert any("Withdrawn" in line["note"] and not line["value"] for line in view["lines"])
    assert view["may_count"] == "Yes, as under control."


@pytest.mark.parametrize("patient", practice.sample.CHOOSABLE)
def test_no_held_value_is_silent(patient):
    found = story.occasions(story.records_of(practice.CHARTS[patient].resources))
    alerts = " ".join(story.doctor_view(found)["alerts"])
    for occasion in (o for o in found if o.held):
        assert f"A reading of {story.long_day(occasion.first)} is in dispute" in alerts


def test_every_held_made_up_pair_warns_when_one_number_is_very_high():
    held_pairs = high = 0
    for _, pair in pairs.generate():
        for occasion in story.occasions([pair.first, pair.second]):
            if not occasion.held:
                continue
            held_pairs += 1
            alerts = story.doctor_view([occasion])["alerts"]
            assert alerts and "in dispute" in alerts[0]
            high += occasion.very_high
            assert occasion.very_high == ("Measure today." in alerts[0])
    assert held_pairs > 40 and high > 5


def test_the_measure_limit_is_compared_in_one_place_only():
    limit = re.compile(r"(<=?|>=?|==)\s*(140|90)\b|\b(140|90)\s*(<=?|>=?|==)")
    code = [p for p in SRC.rglob("*") if p.suffix in (".py", ".sql", ".yml", ".js", ".html")]
    assert [p.name for p in code if limit.search(p.read_text())] == ["bp_control.sql"]


def test_a_unit_nobody_knows_blocks_the_number_and_the_next_run_works(client):
    rows = copy.deepcopy(practice._BASE["marisol-vance"])
    rows["raw_practice"] = [(*row[:-1], "mmhg") for row in rows["raw_practice"]]
    with pytest.raises(warehouse.ChecksFailed):
        warehouse.run(rows)
    assert client.post("/api/build", json=HER).status_code == 200


def test_a_blocked_run_shows_no_number(client, monkeypatch):
    def blocked(_rows):
        raise warehouse.ChecksFailed(["x"])

    monkeypatch.setattr(warehouse, "run", blocked)
    reply = client.post("/api/build", json=HER)
    assert reply.status_code == 422 and "no number" in reply.json()["error"]


def test_loading_the_records_does_not_search_for_a_missing_package_per_value(monkeypatch):
    seen = []

    class Watch:
        def find_spec(self, name, path=None, target=None):
            seen.append(name)

    practice.build({})
    monkeypatch.setattr(sys, "meta_path", [Watch(), *sys.meta_path])
    practice.build({})
    assert seen.count("pandas") <= 1


def test_the_pressed_button_says_what_it_is_doing_and_how_long():
    page = (SRC / "static" / "index.html").read_text()
    assert "about 2 seconds" in page
    assert page.count("e.currentTarget") == 2 and "$(\"build\"));" in page
