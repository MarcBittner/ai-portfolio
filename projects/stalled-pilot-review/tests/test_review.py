import copy

from fastapi.testclient import TestClient

from pilotreview.api import app
from pilotreview.data import PILOTS

c = TestClient(app)


def facts(pilot, **change):
    return {**copy.deepcopy(PILOTS[pilot]["facts"]), **change}


def run(pilot, cloud="azure", **change):
    return c.post("/api/review", json={"facts": facts(pilot, **change), "cloud": cloud})


def gate(r, key):
    return next(g for g in r["gates"] if g["key"] == key)


def test_the_three_pilots_get_three_verdicts():
    assert [run(p).json()["verdict"] for p in PILOTS] == ["fix", "ship", "stop"]


def test_a_good_score_on_few_cases_is_not_proof():
    assert not gate(run("work-orders").json(), "quality")["ok"]
    assert gate(run("work-orders", test_cases=800, test_correct=740).json(), "quality")["ok"]


def test_dependent_repairs_start_after_what_they_need():
    rows = run("work-orders").json()["plan"]
    at = {r["title"].split()[0]: r for r in rows}
    assert at["Log"]["start"] > at["Grow"]["end"]
    assert rows[-1]["start"] > max(r["end"] for r in rows[:-1])


def test_writing_to_records_needs_a_person():
    r = run("support-answers", takes_actions=True, human_review=False).json()
    assert not gate(r, "review")["ok"] and r["verdict"] == "fix"


def test_design_follows_the_facts_and_the_cloud():
    rag = run("support-answers", cloud="aws").json()["architecture"]
    assert "RAG" in rag["name"] and "Bedrock" in " ".join(rag["parts"])
    assert run("invoice-agent").json()["architecture"]["name"].startswith("Rules first")


def test_note_says_stop_and_asks_to_close():
    r = c.post("/api/pilots/invoice-agent/note", json={"facts": facts("invoice-agent")})
    assert "Stop:" in r.json()["text"] and "close this pilot" in r.json()["text"]


def test_wrong_input_is_refused_and_named():
    r = run("work-orders", test_correct=41)
    assert r.status_code == 422 and "test_correct" in r.text
    assert run("work-orders", volume=0).status_code == 422
