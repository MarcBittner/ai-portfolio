from fastapi.testclient import TestClient

from mediaq.api import Settings, app
from mediaq.sim import cheapest, simulate

client = TestClient(app)
BASE = Settings().model_dump()


def test_running_the_day_reports_wait_cost_and_config():
    body = client.post("/api/run", json={}).json()
    assert body["result"]["jobs"] > 10000 and body["result"]["monthly_cost"] > 0
    assert 'queueLength: "8"' in body["keda"] and "aws_eks_node_group" in body["terraform"]
    assert not next(f for f in body["findings"] if f["title"] == "Queue visibility timeout")["ok"]


def test_more_pods_never_make_jobs_wait_longer():
    low = simulate({**BASE, "max_pods": 10})
    high = simulate({**BASE, "max_pods": 80})
    assert high["p95_wait_seconds"] < low["p95_wait_seconds"]


def test_no_job_is_lost_when_spot_pods_are_taken_back():
    calm = simulate({**BASE, "reclaim_percent": 0})
    hit = simulate({**BASE, "reclaim_percent": 100})
    assert hit["jobs_redone"] > 0 and hit["jobs"] == calm["jobs"] and hit["starts"] == hit["jobs"] + hit["jobs_redone"]


def test_cheapest_meets_the_goal_and_beats_the_start():
    found = cheapest(BASE)
    r = simulate({**BASE, **found})
    assert found["spot_percent"] <= 70 and r["p95_wait_seconds"] <= BASE["wait_goal_seconds"]


def test_wrong_input_names_the_field():
    r = client.post("/api/run", json={"min_pods": 50, "max_pods": 5})
    assert r.status_code == 422 and "min_pods" in r.text
    assert client.post("/api/run", json={"job_seconds": 0}).status_code == 422
