from fastapi.testclient import TestClient

from agent_evals.api import app

client = TestClient(app)


def test_health_and_providers_offline():
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["tasks"] == 30 and h["tools"] == 4
    p = client.get("/providers").json()
    assert p["available"]["offline"] is True
    assert p["axes"]["max_steps"] == [2, 4, 8]
    assert p["limits"]["max_k"] == 10


def test_suite_lists_tasks_gold_and_both_descriptions():
    s = client.get("/suite").json()
    assert len(s["tasks"]) == 30 and len(s["tools"]) == 4
    t = next(x for x in s["tasks"] if x["id"] == "t20")
    assert [g["tool"] for g in t["gold"]] == ["search", "convert"]
    assert all(x["terse"] and x["rich"] for x in s["tools"])


def test_run_single_task_has_trajectory_and_diff():
    r = client.post("/run", json={"config": {"planner": "rule"}, "k": 2,
                                  "task_ids": ["t06"]})
    assert r.status_code == 200
    body = r.json()
    assert body["n_runs"] == 2 and body["metrics"]["success_rate"] == 1.0
    traj = body["per_task"][0]["trajectory"]
    assert traj["steps"][0]["tool"] == "calculator" and traj["answer"] == "36"
    assert traj["diff"][0]["status"] == "matched"


def test_run_all_tasks_without_detail():
    r = client.post("/run", json={"detail": False, "k": 1}).json()
    assert r["n_tasks"] == 30 and "trajectory" not in r["per_task"][0]


def test_compare_defaults_to_twelve_configs():
    r = client.post("/compare", json={"k": 3}).json()
    assert r["n_configs"] == 12 and r["leaderboard"][0]["rank"] == 1
    assert all("per_task" not in row for row in r["leaderboard"])


def test_compare_custom_and_sorted():
    r = client.post("/compare", json={"sort_by": "cost", "k": 1, "configs": [
        {"planner": "rule", "max_steps": 4, "descriptions": "rich"},
        {"planner": "rule", "max_steps": 4, "descriptions": "terse"}]}).json()
    assert r["leaderboard"][0]["key"] == "rule|steps4|terse"


def test_findings_and_default_configs():
    f = client.get("/findings").json()
    assert f["n_configs"] == 12 and len(f["findings"]) == 3
    assert len(client.get("/default-configs").json()["configs"]) == 12


def test_index_page_served():
    r = client.get("/")
    assert r.status_code == 200 and "agent-evals" in r.text
