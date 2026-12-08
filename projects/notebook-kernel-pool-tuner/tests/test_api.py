from fastapi.testclient import TestClient

from kpool.api import app

c = TestClient(app)


def test_health_and_state():
    assert c.get("/health").json()["status"] == "ok"
    s = c.get("/api/state").json()
    assert set(s["traces"]) == {"weekday", "launch_spike", "heavy_models"}


def test_replay_and_bounds():
    r = c.post("/api/replay", json={"trace": "weekday", "idle_ttl_min": 20, "warm_pool": 1, "mem_limit_mb": 2048}).json()
    assert r["meets_slo"] and r["policy"]["mem_limit_mb"] == 2048
    assert c.post("/api/replay", json={"trace": "weekday", "idle_ttl_min": 0, "warm_pool": 1, "mem_limit_mb": 2048}).status_code == 422
    assert c.post("/api/replay", json={"trace": "nope", "idle_ttl_min": 5, "warm_pool": 1, "mem_limit_mb": 2048}).status_code == 404


def test_advise_code_and_pasted_reply():
    r = c.post("/api/advise", json={"trace": "weekday"}).json()["result"]
    assert r["verdict"] == "accepted"
    bad = c.post("/api/advise", json={"trace": "weekday", "reply": "idle_ttl_min=2 warm_pool=0 mem_limit_mb=512"}).json()["result"]
    assert bad["verdict"] == "rejected"
    junk = c.post("/api/advise", json={"trace": "weekday", "reply": "scale everything up"}).json()["result"]
    assert junk["verdict"] == "unparsable"


def test_model_path_without_gateway_is_labelled():
    r = c.post("/api/advise", json={"trace": "weekday", "use_model": True}).json()
    import time
    for _ in range(50):
        j = c.get("/api/job/" + r["job"]).json()
        if j["state"] == "done":
            break
        time.sleep(0.1)
    assert j["used"] is False and "Model not used" in j["note"]


def test_kernel_endpoint():
    r = c.post("/api/kernel/run", json={"user": "testuser1", "code": "2 + 2"}).json()
    assert r["out"].strip() == "4"
    assert c.post("/api/kernel/run", json={"user": "../x", "code": "1"}).status_code == 422
    assert c.get("/api/eval").json()["pass"]
