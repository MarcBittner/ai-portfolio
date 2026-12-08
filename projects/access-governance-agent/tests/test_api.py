import time

import pytest
from fastapi.testclient import TestClient

from access_gov.api import app

c = TestClient(app)


@pytest.fixture(scope="module")
def rid():
    r = c.post("/api/runs", json={"delay": 0}).json()["id"]
    for _ in range(100):
        if c.get(f"/api/runs/{r}").json()["status"] != "running":
            break
        time.sleep(0.05)
    return r


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    html = c.get("/").text
    assert "access-governance-agent" in html and "Try this" in html


def test_target_lists_scope():
    t = c.get("/api/target").json()
    assert t["seeded"] == 12 and t["decoys"] == 3 and "payroll" in t["out_of_scope"] and "payroll" not in t["scope"]["apps"]


def test_run_poll_shape(rid):
    d = c.get(f"/api/runs/{rid}").json()
    assert d["status"] == "done" and d["campaign"]["total"] == 12
    assert sum(f["status"] == "rejected" for f in d["findings"]) == 3
    top = [f for f in d["findings"] if f["status"] == "verified"][0]
    assert top["severity"] == "critical" and top["proposal"]["simulation"]


def test_bad_mode_is_rejected():
    assert c.post("/api/runs", json={"mode": "x"}).status_code == 400


def test_probe_blocks_out_of_scope_and_direct_write():
    assert c.post("/api/probe", json={"tool": "list_grants", "app": "payroll"}).json()["allowed"] is False
    assert c.post("/api/probe", json={"tool": "idp_get", "tenant": "other"}).json()["allowed"] is False
    assert c.post("/api/probe", json={"tool": "revoke", "app": "github"}).json()["allowed"] is False
    assert c.post("/api/probe", json={"tool": "list_grants", "app": "crm"}).json()["allowed"] is True


def test_decide_flow_and_errors():
    r = c.post("/api/runs", json={"delay": 0}).json()["id"]
    while c.get(f"/api/runs/{r}").json()["status"] == "running":
        time.sleep(0.05)
    d = c.get(f"/api/runs/{r}").json()
    f = next(x for x in d["findings"] if x["cls"] == "dormant" and x["status"] == "verified")
    bad = c.post(f"/api/runs/{r}/decide/{f['id']}", json={"reviewer": "nobody", "choice": "revoke"})
    assert bad.status_code == 403
    ok = c.post(f"/api/runs/{r}/decide/{f['id']}", json={"reviewer": f["reviewer"], "choice": "revoke"}).json()
    assert ok["proposal"]["status"] == "applied" and ok["campaign"]["decided"] == 1
    again = c.post(f"/api/runs/{r}/decide/{f['id']}", json={"reviewer": f["reviewer"], "choice": "revoke"})
    assert again.status_code == 409
    ev = c.get(f"/api/runs/{r}/evidence.json").json()
    assert ev["chain_ok"] and ev["chain_head"] == ok["chain_head"]
    assert "Bundle sha256" in c.get(f"/api/runs/{r}/evidence.md").text


def test_explain_and_summary_label_the_tier(rid, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = c.get(f"/api/runs/{rid}").json()
    f = next(x for x in d["findings"] if x["status"] == "verified")
    e = c.post(f"/api/runs/{rid}/findings/{f['id']}/explain").json()
    assert e["tier"] == "offline" and e["text"]
    s = c.post(f"/api/runs/{rid}/summary").json()
    assert "12 findings" in s["text"] and s["tier"] == "offline"


def test_kill_endpoint():
    r = c.post("/api/runs", json={"delay": 0.3}).json()["id"]
    assert c.post(f"/api/runs/{r}/kill").json()["kill"] is True
    for _ in range(100):
        if c.get(f"/api/runs/{r}").json()["status"] != "running":
            break
        time.sleep(0.05)
    assert c.get(f"/api/runs/{r}").json()["status"] == "killed"
    assert c.post(f"/api/runs/{r}/summary").status_code == 409


def test_eval_endpoint():
    e = c.get("/api/eval").json()
    assert e["verify"]["recall"] == 1.0 and e["naive"]["precision"] < 1.0
