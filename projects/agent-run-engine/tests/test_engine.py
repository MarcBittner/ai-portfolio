import os
import time

import mongomock
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from agentengine import api, bench, query
from agentengine.engine import Engine, WorkerKilled

REAL = os.environ.get("MONGO_URL")
QUESTION = "How many urgent open records in Europe are older than 7 days?"


@pytest.fixture
def db():
    if not REAL:
        yield mongomock.MongoClient().t
        return
    client = MongoClient(REAL)
    client.drop_database("agentengine_test")
    yield client.agentengine_test
    client.drop_database("agentengine_test")


def make(db, **kw):
    def planner(question, visitor=""):
        return {**query.rules(question), "author": "rules", "note": "test"}

    return Engine(db, step_s=0, planner=planner, **kw)


def no_sleep(_):
    pass


def test_run_completes_and_is_tenant_scoped(db):
    engine = make(db)
    run_id = engine.submit("globex", QUESTION)
    engine.execute(engine.claim("w1"), "w1", sleep=no_sleep)
    run = engine.view(run_id)
    assert run["status"] == "done"
    assert run["steps"][1]["output"]["match"]["tenant"] == "globex"
    assert run["tickets"] == 1


def test_a_claimed_run_is_not_handed_out_again(db):
    engine = make(db, lease_s=30)
    engine.submit("globex", QUESTION)
    assert engine.claim("w1")
    assert engine.claim("w2") is None


def test_killed_worker_resumes_without_a_second_ticket(db):
    engine = make(db, lease_s=-1)
    run_id = engine.submit("northwind", QUESTION, fault="kill")
    with pytest.raises(WorkerKilled):
        engine.execute(engine.claim("w1"), "w1", sleep=no_sleep)
    engine.lease_s = 30
    db.runs.update_one({"_id": run_id}, {"$set": {"lease.until": 0}})
    engine.execute(engine.claim("w2"), "w2", sleep=no_sleep)
    run = engine.view(run_id)
    texts = [e["text"] for e in run["events"]]
    assert run["status"] == "done"
    assert run["tickets"] == 1
    assert any("plan: replayed" in t for t in texts)
    assert any("already exists" in t for t in texts)


def test_stale_worker_cannot_write(db):
    engine = make(db, lease_s=30)
    run_id = engine.submit("northwind", QUESTION)
    old = engine.claim("w1")
    db.runs.update_one({"_id": run_id}, {"$set": {"lease.until": 0}})
    new = engine.claim("w2")
    assert new["fence"] == old["fence"] + 1
    engine.execute(old, "w1", sleep=no_sleep)
    assert engine.view(run_id)["steps"] == []
    engine.execute(new, "w2", sleep=no_sleep)
    assert [s["worker"] for s in engine.view(run_id)["steps"]] == ["w2"] * 4


def test_a_step_slower_than_the_lease_keeps_its_owner(db):
    engine = make(db, lease_s=0.4)
    stolen = []

    def slow_planner(question, visitor=""):
        time.sleep(1.2)
        stolen.append(engine.claim("w2"))
        return {**query.rules(question), "author": "rules", "note": "slow"}

    engine.planner = slow_planner
    run_id = engine.submit("globex", QUESTION)
    engine.execute(engine.claim("w1"), "w1", sleep=no_sleep)
    assert stolen == [None]
    assert engine.view(run_id)["status"] == "done"


@pytest.mark.parametrize("flt", [
    {"$where": "sleep(1)"},
    {"tenant": "globex"},
    {"status": {"$regex": ".*"}},
    {"status": {"$in": "open"}},
    {"status": {"$ne": None}},
    {"age_days": "7"},
])
def test_unsafe_filters_are_refused(flt):
    with pytest.raises(query.Rejected):
        query.validate({"filter": flt})


def test_rules_read_the_sample_question():
    plan = query.rules(QUESTION)
    assert plan["filter"] == {"status": "open", "priority": "urgent", "region": "europe", "age_days": {"$gt": 7}}
    assert query.validate(plan)


@pytest.mark.parametrize("reply", ["not json", '{"filter":{"$where":"1"}}', '{"filter":{}}'])
def test_bad_model_replies_fall_back_to_rules(monkeypatch, reply):
    monkeypatch.setattr(query.llm, "chat", lambda *a, **k: query.llm.Answer(reply, "t", "small model", 1, 1))
    plan = query.plan(QUESTION)
    assert plan["author"] == "rules"
    assert "rejected" in plan["note"]


def test_fairness_cap_lets_the_quiet_tenant_through(db):
    first, capped = bench.fairness(db)["results"]
    assert capped["quiet_last_wait_ticks"] < first["quiet_last_wait_ticks"]
    assert capped["total_ticks"] == first["total_ticks"]


@pytest.mark.skipif(not REAL, reason="needs a MongoDB server")
def test_atomic_claims_never_double_and_the_index_cuts_the_scan(db):
    assert bench.race(db, atomic=True)["double_claims"] == 0
    before, after = bench.claim_cost(db)["results"]
    assert before["docs_examined"] > 20000
    assert after["docs_examined"] == 1


def test_api(db):
    api.state["engine"] = make(db)
    try:
        client = TestClient(api.app)
        assert client.get("/health").status_code == 200
        assert "Agent run engine" in client.get("/").text
        run_id = client.post("/api/runs", json={"question": QUESTION}).json()["id"]
        assert client.get(f"/api/runs/{run_id}").json()["status"] == "queued"
        assert client.post("/api/runs", json={"question": QUESTION, "tenant": "x"}).status_code == 422
        assert client.post("/api/validate", json={"text": '{"$where":"1"}'}).json()["allowed"] is False
    finally:
        api.state.clear()
