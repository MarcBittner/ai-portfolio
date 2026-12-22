from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from delivery_bench.app import app
from delivery_bench.catalog import estimate, extract
from delivery_bench.planner import MAX_PER_REQUIREMENT, Person, plan


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_note_becomes_requirements_with_their_sentence():
    found = dict(extract("We want commercial auto. Texas first. Nothing else."))
    assert found == {"line_of_business": "We want commercial auto.", "state_rollout": "Texas first."}


def test_open_question_is_planned_at_the_largest_answer_and_automation_takes_hours_off():
    assert estimate("conversion", None, {}) == estimate("conversion", "Over 50,000", {})
    assert estimate("conversion", "10,000 to 50,000", {}) == 120
    assert estimate("conversion", "10,000 to 50,000", {"mapping": 60}) == 88


def test_planner_respects_skill_capacity_and_the_weekly_limit():
    people = [Person(1, ("rating",), 32), Person(2, ("claims",), 32)]
    allocations, unplaced = plan(people, {(1, 2): 30}, [("a", "rating", 50)])
    assert unplaced == {}
    assert [a[3] for a in allocations] == [2, MAX_PER_REQUIREMENT, MAX_PER_REQUIREMENT, 8]
    assert {a[1] for a in allocations} == {1}


def test_answers_and_automation_move_the_date(client):
    before = client.post("/api/requests/1/plan", json={}).json()
    assert not before["fits"]
    for r in client.get("/api/requests/1").json()["requirements"]:
        assert client.post(f"/api/requirements/{r['id']}/answer", json={"answer": r["choices"][0]}).status_code == 200
    for code in ("rate_tables", "regression"):
        client.post(f"/api/steps/{code}", json={"automated": True})
    after = client.post("/api/requests/1/plan", json={}).json()
    assert after["hours"] < before["hours"]
    assert after["fits"]


def test_commit_never_overbooks_and_uncommit_restores_the_bench(client):
    start = client.get("/api/board").json()
    assert client.post("/api/requests/2/commit", json={"move_product": True}).status_code == 200
    board = client.get("/api/board").json()
    assert board["over_cells"] <= start["over_cells"]
    assert board["booked_pct"] > start["booked_pct"]
    assert client.post("/api/requests/2/draft", json={"note": "Claims."}).status_code == 409
    client.delete("/api/requests/2/commit")
    assert client.get("/api/board").json() == start


def test_scope_draft_lists_open_questions_and_bad_input_is_refused(client):
    text = client.get("/api/requests/1/scope").text
    assert "Open questions" in text and "Is the state filing approved?" in text
    assert client.post("/api/requests/1/draft", json={"note": ""}).status_code == 422
    assert client.post("/api/requirements/1/answer", json={"answer": "soon"}).status_code == 409
    assert client.get("/api/requests/99").status_code == 404
    rows = client.get("/api/bottlenecks").json()
    assert rows[0]["hours"] >= rows[-1]["hours"] and 99 <= sum(r["share_pct"] for r in rows) <= 101


def test_reset_while_the_page_is_still_reading_does_not_deadlock(client):
    def read(_):
        return [client.post(f"/api/requests/{i}/plan", json={"move_product": True}).status_code for i in (1, 2, 3)]

    with ThreadPoolExecutor(8) as pool:
        reads = pool.map(read, range(40))
        resets = list(pool.map(lambda _: client.post("/api/reset").status_code, range(20)))
        assert set(resets) == {200}
        assert {code for codes in reads for code in codes} == {200}
