from fastapi.testclient import TestClient

from opsdesk import hygiene, observability, reliability
from opsdesk.api import app

client = TestClient(app)


def test_scorecard_worst_first_and_explains_gaps():
    rows = reliability.scorecard()
    assert rows[0]["id"] == "summarizer-agent" and rows[0]["status"] == "red"
    assert [r["score"] for r in rows] == sorted(r["score"] for r in rows)
    sched = next(r for r in rows if r["id"] == "scheduler-agent")
    assert any("PodDisruptionBudget" in g for g in sched["gaps"]) and any("single replica" in g for g in sched["gaps"])


def test_burn_rate_is_error_over_budget():
    assert reliability.burn_rate(0.1, 99.9) == 1.0
    assert reliability.burn_rate(0.5, 99.5) == 1.0


def test_early_warnings_cover_error_trend_memory_and_quota():
    sig = {(w["workload"], w["signal"]) for w in observability.warnings()}
    assert ("summarizer-agent", "memory") in sig
    assert ("summarizer-agent", "error_pct") in sig
    assert any(s == "tokens_k" for _, s in sig)


def test_days_to_limit_none_when_flat_or_falling():
    assert observability.days_to(100.0, [5.0] * 14) is None
    assert observability.days_to(100.0, [float(14 - i) for i in range(14)]) is None


def test_every_warning_carries_a_query():
    assert all("|" in w["kql"] for w in observability.warnings())


def test_time_advance_turns_items_overdue():
    now = hygiene.summary(0)["counts"]
    later = hygiene.summary(30)["counts"]
    assert later["cve_overdue"] > now["cve_overdue"]
    assert later["secret_overdue"] > now["secret_overdue"]


def test_plan_orders_overdue_first_then_by_deadline():
    plan = hygiene.plan(0)
    states = [p["state"] for p in plan]
    assert states == sorted(states, key=lambda s: hygiene.ORDER[s])
    assert plan[0]["state"] == "overdue"


def test_api_endpoints_and_validation():
    assert client.get("/health").status_code == 200
    assert client.get("/api/reliability").json()["red"] >= 1
    assert client.get("/api/hygiene?day=999").status_code == 422
    assert client.get("/api/workloads/nope").status_code == 404
    assert client.get("/api/workloads/summarizer-agent").json()["warnings"]
    assert "AKS" in client.get("/").text
