import pytest
from fastapi.testclient import TestClient

from hrissync.api import app


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


H = {"x-session": "t1"}


def test_guided_path():
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    c.post("/api/reset", headers=H)
    assert c.post("/api/run/hris", headers=H).json()["run"]["created"] == 18
    c.post("/api/run/payroll", headers=H)
    ex = c.post("/api/explain", headers=H, json={"connector": "payroll", "employee_id": "E-1014", "use_model": False}).json()
    assert ex["dry_run"]["fixed"]
    r = c.post("/api/apply-fix", headers=H, json={"connector": "payroll", "config": ex["fix"]["config"], "why": "rename"})
    assert r.status_code == 200
    assert c.post("/api/run/payroll", headers=H).json()["run"]["updated"] == 7
    tr = c.get("/api/trace/E-1014", headers=H).json()
    assert [t["step"] for t in tr["trace"]] == ["created", "held", "updated"]
    state = c.get("/api/state", headers=H).json()
    d = c.post("/api/draft", json={"samples": __import__("json").dumps(state["ats_sample"]), "use_model": False}).json()
    assert d["ready"]
    out = c.post("/api/connector", headers=H, json={"config": d["config"]}).json()
    assert out["run"]["created"] == 3


def test_rejections():
    c = TestClient(app)
    c.post("/api/reset", headers=H)
    c.post("/api/run/hris", headers=H)
    c.post("/api/run/payroll", headers=H)
    from hrissync import vendors

    cfg = vendors.CONFIGS["payroll"]
    assert c.post("/api/apply-fix", headers=H, json={"connector": "payroll", "config": cfg}).status_code == 409
    assert c.post("/api/draft", json={"samples": "not json"}).status_code == 422
    assert c.post("/api/connector", headers=H, json={"config": {"name": "ats", "fields": "x"}}).status_code == 422
    bad = {"name": "ats", "fields": [{"target": "email", "source": "nope", "transform": "copy"}]}
    assert c.post("/api/connector", headers=H, json={"config": bad}).status_code == 409
    assert c.post("/api/run/nope", headers=H).status_code == 404
    assert c.get("/api/state", headers={"x-session": "bad id!"}).status_code == 422
