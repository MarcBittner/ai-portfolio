from fastapi.testclient import TestClient

from plandesk import model
from plandesk.main import app

client = TestClient(app)


def body(**over):
    return {**model.DEFAULTS, **over}


def plan(**over):
    r = client.post("/api/plan", json=body(**over))
    assert r.status_code == 200, r.text
    return r.json()


def test_default_plan_serves_the_peak_within_targets_and_says_why():
    out = plan()
    best = out["plans"][0]
    assert best["meets_demand"] and best["concurrency"] >= 60
    assert best["ttft_ms"] <= 1500 and best["tpot_ms"] <= 50
    assert best["weights_per_gpu"] < best["usable_per_gpu"]
    assert {"Precision", "Memory", "Parallelism", "Batching", "Runtime", "Replicas"} == {k for k, _ in out["reasons"]}
    assert "--tensor-parallel-size" in out["command"] and "Promise nothing" in out["record"]


def test_a_model_that_does_not_fit_is_ruled_out_with_the_reason():
    out = plan(model="moe-670", gpu="g48", gpus_per_node=4, nodes=1)
    assert out["plans"] == []
    assert any("per GPU" in r["why"] for r in out["rejected"])


def test_precision_floor_is_kept():
    assert {p["precision"] for p in plan(lowest_precision="fp16")["plans"]} <= {"fp16"}


def test_tensor_parallel_never_crosses_a_node():
    assert all(p["tp"] <= 4 for p in plan(gpus_per_node=4, nodes=8)["plans"])


def test_benchmark_check_promises_only_below_the_last_passing_level():
    best = plan()["best"]
    bench = "concurrency, ttft_ms, tpot_ms\n10, 500, 20\n20, 800, 30\n40, 4000, 90\n80, 900, 40"
    r = client.post("/api/check", json=body(plan_id=best, bench=bench)).json()
    assert r["passed"] == 20 and r["promise"] == 16
    assert "Promise up to 16" in r["verdict"]


def test_no_promise_when_the_first_level_misses():
    best = plan()["best"]
    r = client.post("/api/check", json=body(plan_id=best, bench="1, 9000, 20\n2, 9000, 20")).json()
    assert r["promise"] == 0 and r["verdict"].startswith("Promise nothing")


def test_sample_benchmark_shows_drift_and_a_knee():
    best = plan()["best"]
    r = client.post("/api/check", json=body(plan_id=best, bench=model.sample_bench())).json()
    assert r["drift"] and r["factor"] > 1.15 and r["promise"] > 0 and not r["rows"][-1]["ok"]
    assert plan(factor=r["factor"])["plans"]


def test_bad_input_is_refused():
    best = plan()["best"]
    r = client.post("/api/check", json=body(plan_id=best, bench="hello\nworld"))
    assert r.status_code == 422 and "line 2" in r.json()["detail"]
    assert client.post("/api/plan", json=body(nodes=0)).status_code == 422
    assert client.post("/api/plan", content=b"x" * 20_000).status_code == 413


def test_page_has_a_tour():
    assert "Guided tour" in client.get("/").text
