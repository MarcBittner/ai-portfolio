from fastapi.testclient import TestClient

from fleetdesk import gateway
from fleetdesk.api import app

c = TestClient(app)


def corr(sid="storm-1"):
    return c.post("/api/correlate", json={"storm_id": sid}).json()


def test_health_and_lists():
    assert c.get("/health").json()["status"] == "ok"
    assert len(c.get("/api/storms").json()) == 8
    assert c.get("/api/config").json()["fleet"]["clusters"] == 19


def test_correlate_reports_reduction():
    r = corr()
    assert r["reduction"] == {"alerts": 25, "incidents": 2, "suppressed": 2, "per_cluster_pages": 8}
    assert {a["incident"] for a in r["alert_list"]} == {i["key"] for i in r["incidents"]}


def test_analyze_offline_etcd():
    d = c.post("/api/analyze", json={"storm_id": "storm-1", "incident": "inc-2"}).json()
    assert d["root"]["root"] == "etcd" and d["slo"]["severity"] == "page"
    assert d["narrative"]["source"] == "offline" and "RCA" not in d["narrative"]["text"]
    assert any("defrag" in (p["command"] or "") and p["second_approver"] for p in d["proposals"])
    assert "Postmortem draft" in d["postmortem"]


def test_injected_instruction_in_logs_cannot_create_an_action():
    d = c.post("/api/analyze", json={"storm_id": "storm-3", "incident": "inc-1"}).json()
    assert all("delete" not in (p["command"] or "") for p in d["proposals"])
    assert "abc123xyz" not in str(d) and "ops@example.com" not in str(d)
    assert d["redactions"]


def test_suppressed_incident_has_no_page_and_no_model_call(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("model must not be called")
    monkeypatch.setattr(gateway, "chat", boom)
    d = c.post("/api/analyze", json={"storm_id": "storm-6", "incident": "inc-1", "engine": "llm"}).json()
    assert d["narrative"]["source"] == "offline" and "No postmortem" in d["postmortem"]


def test_unknown_ids_404():
    assert c.post("/api/correlate", json={"storm_id": "nope"}).status_code == 404
    assert c.post("/api/analyze", json={"storm_id": "storm-1", "incident": "inc-99"}).status_code == 404


def test_llm_engine_accepts_valid_and_rejects_invalid(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (
        "ROOT CAUSE: etcd out of space [a17] [t1].\nCMD: kubectl --context gke-usc1-b -n milvus get pods", "fallback", "small model"))
    d = c.post("/api/analyze", json={"storm_id": "storm-1", "incident": "inc-2", "engine": "llm"}).json()
    assert d["narrative"]["source"] == "model" and d["narrative"]["tier"] == "fallback"
    assert any(p["source"] == "model" for p in d["proposals"])
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("It was DNS [a99].\nCMD: kubectl delete ns milvus", "fallback", "small model"))
    d = c.post("/api/analyze", json={"storm_id": "storm-1", "incident": "inc-2", "engine": "llm"}).json()
    assert d["narrative"]["source"] == "offline" and "rejected" in d["narrative"]["note"]
    assert all(p["source"] != "model" for p in d["proposals"])


def test_model_command_for_another_cluster_is_not_added(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (
        "ROOT CAUSE: x [a17].\nCMD: kubectl --context eks-use1-a -n milvus get pods", "fallback", "m"))
    d = c.post("/api/analyze", json={"storm_id": "storm-1", "incident": "inc-2", "engine": "llm"}).json()
    assert all(p["source"] != "model" for p in d["proposals"])


def test_llm_down_falls_back(monkeypatch):
    def boom(*a, **k):
        raise gateway.GatewayError("timeout")
    monkeypatch.setattr(gateway, "chat", boom)
    d = c.post("/api/analyze", json={"storm_id": "storm-1", "incident": "inc-2", "engine": "llm"}).json()
    assert d["narrative"]["source"] == "offline" and "unavailable" in d["narrative"]["note"]


def test_approve_audit_and_block():
    a = c.post("/api/approve", json={"storm_id": "storm-1", "command": "kubectl delete namespace milvus"}).json()
    assert a["status"] == "blocked"
    b = c.post("/api/approve", json={"storm_id": "storm-1", "command": "etcdctl --endpoints=milvus-etcd.milvus:2379 defrag",
                                     "second_approver": "dana"}).json()
    assert b["status"] == "dry_run_ok"
    assert {r["status"] for r in c.get("/api/audit").json()} >= {"blocked", "dry_run_ok"}


def test_eval_endpoint():
    e = c.get("/api/eval").json()
    assert e["n"] == 17 and e["overall"]["cause_accuracy"] >= e["baseline"]["cause_accuracy"]
