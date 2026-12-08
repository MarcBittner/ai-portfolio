import pytest
from fastapi.testclient import TestClient

from scale_planner import llm, memo, model, reader
from scale_planner.api import SAMPLES, app
from scale_planner.evaluate import run

client = TestClient(app)


def test_today_fits_and_ten_times_does_not():
    assert not model.over(model.Plan(), 1, model.SATURATED)
    assert {"db_writes", "scheduler", "workers", "storage"} <= set(model.over(model.Plan(), 10))


@pytest.mark.parametrize("growth", [3, 5, 10, 12])
def test_best_plan_is_safe_and_under_headroom(growth):
    plan = model.best_plan(growth)
    assert plan and not model.gate(plan) and not model.over(plan, growth)


def test_roadmap_puts_prerequisites_first_and_more_engineers_land_sooner():
    plan = model.best_plan(10)
    road = model.roadmap(plan, 10, 3)
    order = [r["id"] for r in road]
    for i in order:
        assert all(order.index(n) < order.index(i) for n in model.LEVERS[i].needs)
    assert model.roadmap(plan, 10, 10)[-1]["lands_month"] < road[-1]["lands_month"]


def test_negated_prerequisite_is_not_credited():
    got = reader.by_rules(SAMPLES["quick fix"])
    assert "redis_dispatch" in got and "idempotency_keys" not in got


def test_model_cannot_unblock_by_inventing_a_prerequisite(monkeypatch):
    reply = llm.Reply("redis_dispatch, idempotency_keys", "fallback", "small model")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: reply)
    got = reader.read("Move dispatch to Redis.", use_llm=True)
    assert got["levers"] == ["redis_dispatch"] and got["dropped"] == ["idempotency_keys"]
    assert got["source"] == "small model"


def test_unreadable_model_reply_falls_back_and_says_so(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Sure! Great idea.", "free", "x"))
    got = reader.read("Move dispatch to Redis.", use_llm=True)
    assert got["levers"] == ["redis_dispatch"] and "rejected" in got["source"]


def test_memo_rejects_invented_numbers(monkeypatch):
    facts = {"growth": "10", "first": "x (month 3)", "eng_weeks": "40", "usd": "9000", "late": []}
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Saves 75% cost.", "free", "x"))
    out = memo.write(facts, use_llm=True)
    assert out["invented"] == ["75"] and out["text"] == memo.template(facts)


def test_api_blocks_unsafe_signoff_and_accepts_best_plan():
    bad = client.post("/api/approve", json={"levers": ["redis_dispatch"], "session": "t"}).json()
    assert not bad["approved"] and "idempotency_keys" in bad["verdict"]
    plan = client.post("/api/plan", json={}).json()
    assert plan["approvable"]
    ok = client.post("/api/approve", json={"levers": plan["levers"], "shards": plan["shards"],
                                           "schedulers": plan["schedulers"], "session": "t"}).json()
    assert ok["approved"] and len(ok["audit"]) == 2
    assert client.get("/health").status_code == 200 and client.get("/").status_code == 200
    assert client.get("/api/today").json()["components"]


def test_eval_gate():
    assert run()["passed"]
