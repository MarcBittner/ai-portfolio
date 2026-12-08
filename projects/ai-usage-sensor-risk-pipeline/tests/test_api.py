from fastapi.testclient import TestClient

from usage_sensor.api import PIPE, app

c = TestClient(app)


def body(**kw):
    return {"tenant": "finco", "host": "orbitchat.example", "path": "/api/conversation",
            "shape": ["prompt"], "action": "prompt", "text": "hi", **kw}


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "ai-usage-sensor-risk-pipeline" in c.get("/").text


def test_event_inventory_and_reset():
    c.post("/api/reset")
    d = c.post("/api/event", json=body()).json()
    assert d["decision"] == "allow" and [t["stage"] for t in d["trace"]] == [
        "normalize", "classify", "score", "decide"]
    v = c.get("/api/tenant/finco").json()
    assert v["events"] == 1 and v["inventory"][0]["app"] == "orbitchat"
    assert c.get("/api/tenant/devshop").json()["events"] == 0
    c.post("/api/reset")
    assert PIPE.stores["finco"].events == 0


def test_validation_and_unknown_tenant():
    assert c.post("/api/event", json=body(tenant="nope")).status_code == 404
    assert c.get("/api/tenant/nope").status_code == 404
    assert c.post("/api/event", json=body(text="x" * 700)).status_code == 422
    assert c.post("/api/event", json=body(action="hack")).status_code == 422


def test_coach_does_not_record():
    c.post("/api/reset")
    d = c.post("/api/coach", json=body(host="pixelforge.example", text="draw")).json()
    assert d["decision"] == "coach" and d["text"] and d["source"]
    assert c.get("/api/tenant/finco").json()["events"] == 0


def test_eval_and_bench_and_setup():
    assert c.get("/api/eval").json()["pipeline"]["passed"] is True
    assert c.get("/api/bench?n=100").json()["events"] == 100
    s = c.get("/api/setup").json()
    assert set(s["tenants"]) == {"finco", "devshop"} and len(s["samples"]) == 14
