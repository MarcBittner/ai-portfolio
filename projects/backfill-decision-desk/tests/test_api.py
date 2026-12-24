from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from backfill.main import app

client = TestClient(app)


@pytest.fixture
def ask():
    return client.get("/api/sample").json()


def test_wrong_input_that_is_a_whole_model_error_keeps_its_words(ask):
    ask["inputs"]["start"] = "2026-11-01T20:00"
    assert "past" in client.post("/api/plan", json=ask).json()["detail"]
    assert "not a project" in client.post("/api/plan", content="{").json()["detail"]


def test_two_visitors_do_not_see_each_other(ask):
    other = {**ask, "inputs": {**ask["inputs"], "credit_cap": 50}}
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda a: client.post("/api/plan", json=a).json()["advice"]["size"], [ask, other] * 6))
        runs = list(pool.map(lambda a: client.post("/api/rehearse", json=a), [ask, other]))
    assert got == ["M", "S"] * 6
    assert all(r.status_code == 200 and r.json()["results"][2]["wrong"] == 0 for r in runs)


@pytest.mark.parametrize(("change", "says"), [
    ({"bad_to": "2026-10-01"}, "before the first"),
    ({"start": "soon"}, "Start of the repair: this is not a date"),
    ({"column": "worn_hours; drop table x"}, "plain column name"),
    ({"credit_cap": "lots"}, "Most credits you will sign off: this must be a number"),
    ({"credit_cap": -5}, "Most credits you will sign off: this must be 0 or more"),
    ({"speedup": 9}, "this must be 2 or less"),
    ({"keep_days": 1.5}, "Landing keeps (days): this must be a whole number"),
    ({"column": "x" * 5000}, "Bad column: this is too long"),
    ({"column": ""}, "Choose the bad column"),
    ({"night_from": "25:00"}, "01:00"),
])
def test_wrong_input_is_answered_in_words(ask, change, says):
    ask["inputs"].update(change)
    r = client.post("/api/plan", json=ask)
    assert r.status_code == 422 and says in r.json()["detail"]


@pytest.mark.parametrize("manifest", [
    {}, {"nodes": []}, {"nodes": {"a": {"resource_type": "model"}}}, {"nodes": {"a": {"resource_type": "model", "name": "x", "config": 3}}},
    {"nodes": {"a": {"resource_type": "model", "name": "x", "relation_name": "x; attach 'y'"}}},
    {"nodes": {"a": {"resource_type": "model", "name": "x", "depends_on": {"nodes": ["b"]}},
               "b": {"resource_type": "model", "name": "y", "depends_on": {"nodes": ["a"]}}}},
])
def test_a_broken_manifest_is_refused(ask, manifest):
    assert client.post("/api/plan", json={**ask, "manifest": manifest}).status_code == 422


def test_a_bad_deadline_is_refused(ask):
    ask["manifest"]["exposures"]["exposure.monitor_platform.revenue_pack"]["config"]["meta"]["due"] = "Tuesday"
    r = client.post("/api/plan", json=ask)
    assert r.status_code == 422 and "Weekly revenue pack" in r.json()["detail"]


def test_the_runbook_is_the_text_that_ran(ask):
    p = client.post("/api/plan", json=ask).json()
    for step in p["steps"]:
        for sql in step["sql"]:
            assert sql + ";" in p["runbook"]
