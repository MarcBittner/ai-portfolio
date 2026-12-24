import itertools
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from signalchain import api, data, reader, rules
from signalchain.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.notes_read.clear()


def connect(week=0):
    return {s["id"]: s for s in client.post("/api/connect", json={"week": week}).json()["sites"]}


def brief(week=0, site="quarry"):
    return client.post(f"/api/sites/{site}/brief", json={"week": week})


def check(text, week=0, site="quarry"):
    return client.post(f"/api/sites/{site}/check", json={"week": week, "text": text})


def test_raw_records_carry_no_verdict():
    body = client.get("/api/records").json()
    assert body["as_of"] == "2026-03-02"
    quarry = body["sites"][0]
    assert len(quarry["records"]) == 9 and "score" not in quarry


def test_the_chain_breaks_and_recovers():
    first, broken, back = (connect(week)["quarry"] for week in (0, 1, 2))
    assert [(s["score"], s["band"], s["previous_score"]) for s in (first, broken, back)] == [
        (78, "Pursue", None), (50, "Watch", 78), (91, "Pursue", 50)]
    assert "[R10]" not in brief(1).json()["text"]
    note = next(r for r in back["records"] if r["note_reading"])
    assert note["kind"] == "preapplication"


def test_the_other_sites_show_the_limits():
    now, later = connect(0), connect(1)
    assert (now["junction"]["score"], later["junction"]["score"]) == (52, 79)
    assert now["elm"]["score"] == 8 and now["harbor"]["score"] == 10
    assert now["harbor"]["links"] == [] and now["harbor"]["not_links"][0]["lots"] == ["40", "42"]


def test_two_visitors_do_not_move_each_other():
    assert connect(0)["quarry"]["score"] == 78
    assert connect(2)["quarry"]["score"] == 91
    assert "scored 78 out of 100" in brief(0).json()["text"]
    assert "scored 91 out of 100" in brief(2).json()["text"]


def test_next_week_is_one_week_later_and_records_arrive_in_their_week():
    days = [date.fromisoformat(d) for d in data.WEEKS]
    assert all(b - a == timedelta(days=7) for a, b in itertools.pairwise(days))
    for site in data.SITES.values():
        for week, batch in enumerate(site["batches"]):
            for rec in batch:
                assert rec["date"] <= data.WEEKS[week]
                assert week == 0 or rec["date"] > data.WEEKS[week - 1]


def test_the_agent_behind_a_link_can_be_read_in_the_records():
    site = connect()["quarry"]
    agents = {r["agent"] for r in site["records"] if r["id"] in site["links"][0]["records"]}
    assert agents == {site["links"][0]["agent"]}


def test_the_brief_leaves_out_private_events_but_says_the_score_counts_internal_records():
    text = brief().json()["text"]
    assert "[R" in text and reader.INTERNAL in text
    assert not reader.PRIVATE.search(text) and "[R1]" not in text and "[R9]" not in text
    assert check(text).json()["problems"] == []
    assert check(text + "\nThe owner is getting divorced.").json()["problems"]
    assert any("internal" in p for p in check(text.replace(reader.INTERNAL, "")).json()["problems"])
    assert reader.INTERNAL not in brief(site="junction").json()["text"]


def test_every_site_has_a_sound_brief_or_says_why_not():
    for week in range(len(data.WEEKS)):
        for site_id, site in connect(week).items():
            r = brief(week, site_id)
            if site["band"] == "Leave":
                assert r.status_code == 409
            else:
                assert check(r.json()["text"], week, site_id).json()["problems"] == []


def test_the_brief_uses_the_same_reading_of_a_note_as_the_screen(monkeypatch):
    connect(2)
    monkeypatch.setattr(reader, "read_note", lambda *_: {"kind": "other", "quote": "", "source": "m", "why_not_model": ""})
    assert "scored 91 out of 100" in brief(2).json()["text"]


def test_a_note_read_by_the_rules_is_offered_to_the_model_again(monkeypatch):
    connect(2)
    reading = {"kind": "preapplication", "quote": "six-storey", "source": "test model", "why_not_model": ""}
    monkeypatch.setattr(reader, "read_note", lambda *_: reading)
    note = next(r for r in connect(2)["quarry"]["records"] if r["note_reading"])
    assert note["note_reading"]["source"] == "test model"


def test_wrong_input_and_health():
    assert client.get("/health").status_code == 200
    assert brief(site="nowhere").status_code == 404
    assert check("").status_code == 422
    assert check("x" * 4001).status_code == 422
    for week in (-1, len(data.WEEKS), "x"):
        assert client.post("/api/connect", json={"week": week}).status_code == 422


def test_an_unknown_page_leads_back_to_the_app_but_an_unknown_api_path_does_not():
    r = client.get("/nowhere", follow_redirects=False)
    assert r.status_code == 307 and r.headers["location"] == "/"
    assert client.get("/api/nowhere").status_code == 404


def test_the_bands_sent_to_the_screen_are_the_ones_used():
    bands = client.post("/api/connect", json={"week": 0}).json()["bands"]
    assert rules.band(bands["Pursue"]) == "Pursue" and rules.band(bands["Pursue"] - 1) == "Watch"
    assert rules.band(bands["Watch"]) == "Watch" and rules.band(bands["Watch"] - 1) == "Leave"
