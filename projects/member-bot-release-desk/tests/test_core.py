import pytest
from fastapi.testclient import TestClient

from botdesk import engine
from botdesk.api import app

client = TestClient(app)


def test_draft_is_held_and_names_the_regressions():
    r = engine.run(engine.PRESETS["draft"])
    assert not r["ship"]
    assert "T12" in r["regressions"]  # cancel taken off the hand-off list
    by = {x["id"]: x for x in r["rows"]}
    assert by["T06"]["cause"] == "Two causes: old data and the wrong claim"
    stale = engine.grade(engine.CASES[5], {**engine.PRESETS["fixed"], "source": "snapshot"})
    assert stale["cause"] == "Old data: last night's copy"
    assert by["T11"]["cause"] == "Promised a payment date the API does not hold"


def test_fixed_passes_every_case_and_ships():
    r = engine.run(engine.PRESETS["fixed"])
    assert [x["id"] for x in r["rows"] if not x["passed"]] == []
    assert r["ship"] and r["metrics"]["wrong_answers"] == 0
    assert r["metrics"]["automation"] > 50


def test_one_bad_setting_holds_the_release():
    cfg = {**engine.PRESETS["fixed"], "handoff": ["emergency", "dispute", "unknown"]}
    r = engine.run(cfg)
    assert not r["ship"] and r["regressions"] == ["T12"]


def test_handoff_carries_live_data_for_the_agent():
    r = engine.answer("M-104", "When will I get paid for my claim?", engine.PRESETS["fixed"])
    assert r["handoff"]["group"] == "Claims" and "C-4240" in r["handoff"]["agent_note"]


def test_a_template_cannot_reach_objects():
    assert engine.fill("{id.__class__} {id}", {"id": "C-1"}) == "{id.__class__} C-1"


def test_api_runs_an_added_case():
    case = {"id": "V01", "member": "M-102", "question": "Is my exam claim stuck?", "intent": "claim_status",
            "outcome": "answer", "must": ["itemized invoice"]}
    body = {"config": engine.PRESETS["fixed"], "extra": [case]}
    r = client.post("/api/run", json=body).json()
    assert r["metrics"]["cases"] == 19 and r["rows"][-1]["passed"]


@pytest.mark.parametrize("change,field", [({"member": "M-999"}, "member"), ({"question": ""}, "question")])
def test_bad_input_names_the_field(change, field):
    body = {"member": "M-101", "question": "hi", "config": engine.PRESETS["fixed"], **change}
    r = client.post("/api/ask", json=body)
    assert r.status_code == 422 and r.json()["error"].startswith(field)
