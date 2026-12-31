import pytest
from fastapi.testclient import TestClient

from shortlist import reader, search
from shortlist.app import create_app
from shortlist.build import record_measure

SHOE = reader.samples()[0]["brief"]


@pytest.fixture(scope="module")
def client(database, model):
    return TestClient(create_app(search.Store(database, model=model)))


def test_health_page_and_start(client):
    assert client.get("/health").json() == {"ok": True, "ranked_by": "meaning"}
    assert "Find ten creators" in client.get("/").text
    start = client.get("/api/start").json()
    assert start["creators"] == 400 and len(start["samples"]) == 3


def test_a_brief_gives_ten_then_a_correction_gives_the_change(client):
    first = client.post("/api/find", json={"brief": SHOE}).json()
    assert first["read_by"] == "recorded" and len(first["ten"]) == 10
    corrected = first["conditions"] | {"max_fee": 9000}
    second = client.post("/api/find", json={"brief": SHOE, "conditions": corrected, "previous": first["conditions"]})
    assert second.json()["read_by"] == "you" and second.json()["changes"]["came_in"]


@pytest.mark.parametrize("body", [
    {"brief": "x" * 1501},
    {"brief": "   "},
    {"brief": "shoe", "conditions": {"topic": "Running' or 1=1 --"}},
    {"brief": "shoe", "conditions": {"max_fee": -1}},
    {"brief": "shoe", "sql": "drop table creators"},
])
def test_bad_input_is_refused_with_422(client, body):
    assert client.post("/api/find", json=body).status_code == 422


def test_a_huge_body_is_refused(client):
    assert client.post("/api/find", json={"brief": "x" * 30_000}).status_code == 413


def test_two_visitors_do_not_see_each_others_changes(client):
    first = client.post("/api/find", json={"brief": SHOE}).json()
    client.post("/api/find", json={"brief": SHOE, "conditions": first["conditions"] | {"max_fee": 200}})
    assert client.post("/api/find", json={"brief": SHOE}).json() == first


def test_the_measure_is_counted_for_both_ways_of_ranking(database, model, tmp_path):
    import json
    import shutil
    from pathlib import Path

    copy = tmp_path / "creators.db"
    shutil.copy(database, copy)
    record_measure(copy, model, json.loads((Path(__file__).parents[1] / "eval" / "briefs.json").read_text()))
    assert search.Store(copy, model=model).measured()["briefs"] == 30
    assert search.Store(copy, model=None).measured()["briefs"] == 30
