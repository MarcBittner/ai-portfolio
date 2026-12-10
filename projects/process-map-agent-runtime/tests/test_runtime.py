import asyncio
import os

import pytest
from fastapi.testclient import TestClient

from processrun import llm
from processrun.engine import execute
from processrun.evals import run_eval
from processrun.process import STEP_IDS, check_extraction
from processrun.store import Store
from processrun.supervisor import supervise


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def store(tmp_path):
    return Store(str(tmp_path / "runs.db"))


class Crash(Exception):
    pass


def crash():
    raise Crash


def test_independent_steps_run_concurrently(store):
    run_id = store.create_run("clean", None)
    asyncio.run(execute(store, run_id, 1, pace=0.1))
    spans = {s["step"]: s for s in store.spans(run_id)}
    parallel = [spans[s] for s in ("extract_invoice", "find_vendor", "find_order")]
    assert max(s["start"] for s in parallel) < min(s["end"] for s in parallel)


def test_a_step_only_sees_what_it_declares(store):
    run_id = store.create_run("clean", None)
    asyncio.run(execute(store, run_id, 1, pace=0))
    spans = {s["step"]: s for s in store.spans(run_id)}
    assert set(spans["find_order"]["context"]) == {"read_email"}


def test_resume_restores_saved_steps_and_writes_once(store):
    run_id = store.create_run("clean", "post_payment")
    with pytest.raises(Crash):
        asyncio.run(execute(store, run_id, 1, pace=0, die=crash))
    assert "post_payment" not in store.journal(run_id)
    assert asyncio.run(execute(store, run_id, 2, pace=0)) == "completed"
    assert [e["kind"] for e in store.effects(run_id)] == ["email", "payment"]
    restored = {s["step"] for s in store.spans(run_id) if s["status"] == "replayed"}
    assert {"read_email", "extract_invoice", "match"} <= restored


def test_real_worker_process_is_killed_and_replaced(store):
    run_id = store.create_run("clean", "find_order")
    status = asyncio.run(supervise(store, run_id, {"PACE": "0.1"}))
    assert status == "completed"
    assert store.run(run_id)["restarts"] == 1
    assert len({s["worker"] for s in store.spans(run_id)}) == 2


def test_overbilled_invoice_is_held_and_not_paid(store):
    run_id = store.create_run("overbilled", None)
    assert asyncio.run(execute(store, run_id, 1, pace=0)) == "held"
    assert [e["kind"] for e in store.effects(run_id)] == ["email"]


@pytest.mark.parametrize("reply", [
    '{"invoice": "INV-1", "amount_usd": 99.00}',
    '{"invoice": "INV-999", "amount_usd": 10.00}',
    "the total is ten dollars",
])
def test_invented_model_values_are_refused(reply):
    with pytest.raises(ValueError):
        check_extraction(reply, "Invoice INV-1, total 10.00 USD")


def test_a_bad_model_answer_falls_back_to_rules_and_says_so(store, monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("nonsense", "t", "m", 0, 0))
    run_id = store.create_run("wordy", None)
    asyncio.run(execute(store, run_id, 1, pace=0))
    out = store.journal(run_id)["extract_invoice"]
    assert out["source"] == "rules (fallback)" and out["amount_usd"] == 1615.50


def test_eval_kills_after_every_step():
    report = asyncio.run(run_eval((None, "match", "post_payment")))
    assert report["passed"], report["rows"]
    assert len(STEP_IDS) == 8


def test_api_and_metrics(tmp_path, monkeypatch):
    monkeypatch.setenv("RUN_DB", str(tmp_path / "api.db"))
    monkeypatch.setenv("PYTHONPATH", os.path.join(os.path.dirname(__file__), "..", "src"))
    from processrun import api

    monkeypatch.setattr(api, "store", Store())
    with TestClient(api.app) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert client.post("/api/runs", json={"case": "nope"}).status_code == 422
        run_id = client.post("/api/runs", json={"case": "clean"}).json()["id"]
        for _ in range(200):
            if client.get(f"/api/runs/{run_id}").json()["done"]:
                break
            import time
            time.sleep(0.1)
        assert client.get(f"/api/runs/{run_id}").json()["status"] == "completed"
        assert 'agent_runs_total{status="completed"} 1' in client.get("/metrics").text
