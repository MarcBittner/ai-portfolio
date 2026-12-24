from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from test_plan import two_marts

from stackdesk.main import app
from stackdesk.sample_data import sample_files


@pytest.fixture(scope="module")
def web():
    with TestClient(app) as c:
        yield c


def test_the_sample_plan_and_a_readers_own_files(web):
    assert web.get("/health").json() == {"status": "ok"}
    assert web.post("/api/plan", json={}).json()["today"] == "2026-12-07"
    own = web.post("/api/plan", json={"files": two_marts()}).json()
    assert [i["id"] for i in own["items"] if i["kind"] == "stop"] == ["stop:dead"]


def test_one_changed_file_is_read_with_the_rest_of_the_sample(web):
    team = sample_files()["team.yaml"].replace("name: Ines, hours: 6", "name: Ines, hours: 0")
    p = web.post("/api/plan", json={"files": {"team.yaml": team}}).json()
    fix = next(i for i in p["items"] if i["kind"] == "fix")
    assert not fix["chosen"] and "Ines" in fix["why_not"]


def test_a_breaking_plan_is_refused_and_works_again_when_put_back(web):
    bad = {"choices": {"stop_anyway": ["exposure.northlane.sales_forecast"]}}
    assert web.post("/api/plan", json=bad).json()["broken"][0]["name"] == "Sales forecast"
    r = web.post("/api/change-set", json=bad)
    assert r.status_code == 409 and "Sales forecast" in r.json()["detail"]
    assert web.post("/api/note", json=bad).status_code == 409
    assert "+enabled: false" in web.post("/api/change-set", json={}).json()["text"]


@pytest.mark.parametrize("body,code", [
    ({"files": {"team.yaml": "people: 4"}}, 422), ({"files": {"other.txt": "x"}}, 422),
    ({"choices": {"window_days": 1}}, 422), ({"choices": {"hours": {"Ines": "x"}}}, 422), ([1], 422),
    ({"files": {"reads.csv": "x" * (9 * 1024 * 1024)}}, 413),
])
def test_wrong_input_is_answered_not_crashed(web, body, code):
    r = web.post("/api/plan", json=body)
    assert r.status_code == code and r.json()["detail"]


def test_two_visitors_do_not_see_each_other(web):
    def visit(k):
        choices = {"priority": "money"} if k % 2 else {"stop_anyway": ["exposure.northlane.support_queue"]}
        return k, web.post("/api/plan", json={"choices": choices}).json()

    with ThreadPoolExecutor(8) as pool:
        for k, p in pool.map(visit, range(16)):
            assert (p["priority"], bool(p["broken"])) == (("money", False) if k % 2 else ("trust", True))


def test_a_model_that_is_down_is_said_on_the_note(web, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = web.post("/api/note", json={}).json()
    assert r["source"].startswith("Fixed template") and "did not answer" in r["checked"]
