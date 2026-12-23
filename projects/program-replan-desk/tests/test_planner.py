import pytest
from fastapi.testclient import TestClient

from replan import data, planner
from replan.api import app


@pytest.mark.parametrize("slip", [0, 10, 20])
@pytest.mark.parametrize("second_env", [False, True])
def test_schedule_respects_dependencies_people_and_environments(slip, second_env):
    tasks = {t["id"]: t for t in planner.schedule(slip, second_env=second_env)}
    after = {t["id"]: t["after"] for t in data.TASKS}
    for key, task in tasks.items():
        assert all(tasks[d]["end"] <= task["start"] for d in after[key] if d in tasks)
    env_tasks = {t["id"] for t in data.TASKS if t["env"]}
    for now in range(max(t["end"] for t in tasks.values())):
        running = [t for t in tasks.values() if t["start"] <= now < t["end"]]
        for role, people in data.CAPACITY.items():
            if role != "environment":
                assert sum(t["role"] == role for t in running) <= people
        assert sum(t["id"] in env_tasks for t in running) <= 1 + (second_env and now >= data.SECOND_ENV_READY)


def test_sandbox_slip_moves_release_two_only():
    on_plan, slipped = planner.plan(0), planner.plan(10)
    assert [r["days_late"] for r in on_plan["releases"]] == [0, 0]
    assert slipped["releases"][0] == on_plan["releases"][0]
    assert slipped["releases"][1]["days_late"] == 4
    assert slipped["finance"]["eac"] > on_plan["finance"]["eac"]


def test_recommendation_follows_date_then_margin():
    def pick(slip):
        return next(o for o in planner.options(slip) if o["recommended"])

    assert pick(0)["id"] == "move"
    assert (pick(10)["id"], pick(10)["days_late"]) == ("narrow", 0)
    assert pick(15)["days_late"] == min(o["days_late"] for o in planner.options(15)) > 0


def test_chosen_option_changes_the_plan_and_the_update():
    plan = planner.plan(10, "narrow")
    assert plan["releases"][1]["days_late"] == 0
    assert {t["id"] for t in plan["tasks"] if t["release"] == "R3"} == {"credit", "bulk", "credittest"}
    assert "Decision recorded: Narrow Release 2." in plan["update"]
    assert "Decision needed" in planner.plan(10)["update"]


def test_release_is_ready_only_when_on_time_and_checked():
    ids = tuple(f"R2.{k}" for k, _ in data.CHECKS["R2"])
    assert planner.plan(10, None, ids)["readiness"]["R2"]["verdict"].startswith("Not ready: forecast")
    assert planner.plan(10, "narrow", ids)["readiness"]["R2"]["verdict"] == "Ready to decide: go"
    assert planner.plan(10, "narrow", ids[1:])["readiness"]["R2"]["verdict"] == "Not ready: 1 launch check open"


def test_http():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert "Where the program stands" in client.get("/").text
    assert client.get("/api/plan").json()["external"]["slip"] == 10
    assert client.get("/api/plan?option=other").status_code == 422
    assert client.get("/api/plan?slip=99").status_code == 422
