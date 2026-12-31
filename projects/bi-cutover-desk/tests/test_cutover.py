import itertools

import pytest
from fastapi.testclient import TestClient

from bi_cutover import core
from bi_cutover.api import app


def test_differences_block_signoff_until_the_definition_matches():
    c = TestClient(app)
    first = c.get("/api/validate/R01").json()
    assert first["differences"]
    refused = c.post("/api/signoff/R01", json={"name": "Priya"})
    assert refused.status_code == 409 and "differ" in refused.json()["detail"]
    hint = first["hint"]
    assert (hint["option"], hint["value"], hint["cells_left"]) == ("date", "ship", 0)
    assert c.post("/api/validate/R01", json={"date": "ship"}).json()["differences"] == []
    assert c.post("/api/signoff/R01", json={"name": "Priya"}).status_code == 200
    assert "Priya" in c.get("/api/plan.csv").text
    c.post("/api/validate/R01", json={"date": "order"})
    assert "Priya" not in c.get("/api/plan.csv").text


@pytest.mark.parametrize("rid", list(core.CHECKED))
def test_every_checked_report_reaches_a_match_by_following_the_hints(rid):
    db, d = core.database(), dict(core.DEFAULTS)
    for _ in itertools.repeat(None, 3):
        v = core.validate(db, rid, d)
        if not v["differences"]:
            break
        d[v["hint"]["option"]] = v["hint"]["value"]
    assert core.validate(db, rid, d)["differences"] == []


def test_rationalisation_and_overrides():
    c = TestClient(app)
    by_id = {r["id"]: r for r in c.get("/api/state").json()["reports"]}
    assert by_id["R08"]["decision"] == "Retire"
    assert by_id["R05"]["decision"] == "Merge" and "R01" in by_id["R05"]["why"]
    assert by_id["R01"]["decision"] == "Rebuild"
    assert c.post("/api/reports/R05/decision", json={"decision": "Retire", "reason": ""}).status_code == 422
    assert c.post("/api/reports/R05/decision", json={"decision": "Retire", "reason": "owner left"}).status_code == 200
    assert {r["id"]: r for r in c.get("/api/state").json()["reports"]}["R05"]["decision"] == "Retire"
    other = TestClient(app).get("/api/state").json()["reports"]
    assert next(r for r in other if r["id"] == "R05")["decision"] == "Merge"


def test_questions_answer_from_defined_measures_or_refuse():
    c = TestClient(app)
    a = c.post("/api/ask", json={"question": "revenue by channel in August"}).json()
    assert a["answered"] and len(a["rows"]) == 3 and "2026" in a["title"]
    for q in ("what is our profit margin", "salary by region"):
        assert c.post("/api/ask", json={"question": q}).json()["answered"] is False
