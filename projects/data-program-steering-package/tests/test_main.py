import pytest
import yaml
from fastapi.testclient import TestClient

from steeringpack.board import percent
from steeringpack.main import SAMPLE_TEXT, app

client = TestClient(app)


@pytest.fixture
def program():
    return client.get("/api/sample").json()["program"]


def ask(program, **more):
    return client.post("/api/board", json={"program": program, **more})


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "steering committee" in client.get("/").text


def test_the_start_breaks_limits_and_the_suggestion_does_not(program):
    b = ask(program).json()
    assert b["first"] == b["mine"] and b["mine"]["broken"] == ["pack", "margin"]
    assert b["mine"]["margin"] == 26.7 and b["mine"]["milestones"]["pack"] == {"date": "2027-04-16", "late": 5}
    assert b["suggested"]["broken"] == [] and b["way_out"] == []


def test_each_line_shows_the_program_with_that_one_answer(program):
    b = ask(program).json()
    for e in b["events"]:
        for o in e["options"]:
            again = ask(program, picks={**b["mine"]["picks"], e["id"]: o["id"]}).json()["mine"]
            assert (again["margin"], again["ask"], again["broken"]) == (o["margin"], o["ask"], o["broken"])


def test_the_note_carries_the_figures_of_the_package(program):
    b = ask(program, picks=ask(program).json()["suggested"]["picks"]).json()
    assert "$38,900" in b["note"] and "$47,300 of the $50,000" in b["note"] and "by Wed 3 Mar" in b["note"]


def test_two_visitors_do_not_see_each_other(program):
    other = yaml.safe_load(yaml.safe_dump(program))
    other["contract"]["client_reserve"] = 0
    mine = ask(program).json()
    assert ask(other).json()["suggested"]["ask"] == 0
    assert ask(program).json() == mine


def test_a_margin_just_below_the_floor_is_not_rounded_up():
    assert percent(29.97) == 29.9 and percent(30) == 30.0


def test_own_text_is_read_and_faults_are_named(program):
    assert client.post("/api/read", json={"text": SAMPLE_TEXT}).json() == program
    bomb = "a: &a [x]\nb: [" + ", ".join(["*a"] * 30) + "]"
    for text, says in [("a: [", "line"), ("just words", "must hold a program"), (bomb, "aliases"), ("", "must hold"),
                       (SAMPLE_TEXT.replace("role: pe", "role: nobody", 1), "nobody"), ("[" * 5000, "YAML"),
                       (SAMPLE_TEXT.replace("fee: 1180000", "fee: .nan"), "fee"),
                       (SAMPLE_TEXT.replace("people: 3", "people: 0"), "cannot be planned")]:
        r = client.post("/api/read", json={"text": text})
        assert r.status_code == 422 and says in r.json()["detail"], (text[:40], r.text)


def test_wrong_requests_get_a_plain_answer(program):
    assert ask(program, picks={"access": "wait"}).status_code == 422
    assert client.post("/api/board", json={"program": {}}).status_code == 422
    assert client.post("/api/board", content=b"x" * 300_000).status_code == 413


def test_a_week_can_pass_again_and_again(program):
    for _ in range(12):
        program = client.post("/api/week", json=program).json()
        assert ask(program).status_code == 200
