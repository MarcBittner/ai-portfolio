from fastapi.testclient import TestClient

from mfad import api, llm


def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


class Reply:
    def __init__(self, text, tier="free", label=""):
        self.text, self.tier, self.label = text, tier, label


def test_health_and_index(monkeypatch):
    c = client(monkeypatch)
    h = c.get("/health").json()
    assert h["status"] == "ok" and h["llm_gateway"] is False
    page = c.get("/").text
    assert "Maritime fleet application security desk" in page
    assert "Synthetic data" in page and "tryit-b" in page
    assert "Threat-model the fleet" in page and "Tune the CI/CD gate" in page


def test_architecture_and_register(monkeypatch):
    c = client(monkeypatch)
    arch = c.get("/api/architecture").json()
    assert arch["counts"]["services"] == 7 and len(arch["portfolio"]) == 7
    assert arch["portfolio"][0]["id"] == "uplink-gateway"
    r = c.get("/api/register/uplink-gateway").json()
    assert r["app"]["id"] == "uplink-gateway" and r["summary"]["open"] == 11
    assert c.get("/api/register/nope").status_code == 404
    csv = c.get("/api/register/edge-agent/csv")
    assert csv.headers["content-type"].startswith("text/csv") and csv.text.startswith("id,threat")
    assert c.get("/api/register/nope/csv").status_code == 404
    p = c.get("/api/pattern/edge-agent")
    assert p.text.startswith("# Secure design pattern: Vessel edge agent")
    assert c.get("/api/pattern/nope").status_code == 404


def test_notes_offline(monkeypatch):
    c = client(monkeypatch)
    n = c.post("/api/register/uplink-gateway/note", json={"model": False}).json()
    assert "open of" in n["text"] and n["source"] == "rules-written note (no model configured)"
    assert c.post("/api/register/nope/note", json={"model": False}).status_code == 404
    s = c.get("/api/design/samples").json()["samples"]
    assert set(s) == {"command_edge_v2", "telemetry_v2", "voyage_plan_hardened"}
    r = c.post("/api/design", json={"sample": "command_edge_v2"}).json()
    assert r["verdict"] == "HOLD" and r["label"].startswith("Command relay v2")
    assert c.post("/api/design", json={"sample": "nope"}).status_code == 404
    assert c.post("/api/design", json={}).status_code == 400
    assert c.post("/api/design", json={"facts": {}}).json()["verdict"] == "HOLD"
    n = c.post("/api/design/note", json={"sample": "telemetry_v2", "model": False}).json()
    assert "conditions" in n["text"].lower() and n["verdict"] == "SHIP WITH CONDITIONS"
    owned = c.post("/api/design", json={"facts": s["voyage_plan_hardened"]["facts"], "label": "Mine"}).json()
    assert owned["verdict"] == "SHIP" and owned["label"] == "Mine"


def test_code_review_endpoint(monkeypatch):
    c = client(monkeypatch)
    r = c.post("/api/code/review", json={}).json()
    assert r["counts"]["findings"] == 10 and r["counts"]["cleared"] == 6
    assert any(f["class"] == "sql_injection" for f in r["findings"])


def test_assess_endpoint_and_kill_switch(monkeypatch):
    c = client(monkeypatch)
    r = c.post("/api/assess", json={"session": "s1"}).json()
    assert r["stopped"] is False and len(r["merged"]) == 13 and len(r["cleared"]) == 4
    assert c.post("/api/assess/kill", json={"session": "s1"}).json()["stopped"] is True
    stopped = c.post("/api/assess", json={"session": "s1"}).json()
    assert stopped["stopped"] is True and stopped["requests_used"] == 0 and stopped["merged"] == []
    other = c.post("/api/assess", json={"session": "s2"}).json()
    assert other["stopped"] is False
    assert c.post("/api/assess/reset", json={"session": "s1"}).json()["stopped"] is False
    assert c.post("/api/assess", json={"session": "s1"}).json()["stopped"] is False


def test_scope_endpoint(monkeypatch):
    c = client(monkeypatch)
    denied = c.post("/api/assess/scope", json={"method": "GET", "path": "/latest/meta-data/",
                                               "host": "https://metadata.example"}).json()
    assert denied["allowed"] is False and "outside the assessment scope" in denied["reason"]
    ok = c.post("/api/assess/scope", json={"method": "GET", "path": "/voyages/active",
                                           "host": "fleet-target.internal"}).json()
    assert ok["allowed"] is True and ok["status"] == 200


def test_cicd_and_workflow_endpoints(monkeypatch):
    c = client(monkeypatch)
    k = c.get("/api/cicd/knobs").json()
    assert len(k["knobs"]) == 10 and len(k["tools"]) == 4
    base = c.post("/api/cicd/scan", json={"tuning": {}}).json()
    assert base["gate"]["mode"] == "report-only"
    tuned = c.post("/api/cicd/scan", json={"tuning": {x["id"]: True for x in k["knobs"]}}).json()
    assert tuned["overall"]["precision"] == 1.0 and tuned["gate"]["verdict"] == "BLOCK"
    assert c.post("/api/cicd/scan", json={"tuning": {"nope": True}}).status_code == 400
    wf = c.get("/api/workflow/samples").json()["samples"]
    assert set(wf) == {"baseline", "hardened"}
    r = c.post("/api/workflow/review", json={"sample": "baseline"}).json()
    assert r["verdict"] == "BLOCK"
    r = c.post("/api/workflow/review", json={"sample": "hardened"}).json()
    assert r["verdict"] == "PASS"
    assert c.post("/api/workflow/review", json={"sample": "nope"}).status_code == 404
    assert c.post("/api/workflow/review", json={"workflow": "  "}).status_code == 400
    pasted = c.post("/api/workflow/review", json={"workflow": "on: pull_request\njobs: {}\n"}).json()
    assert pasted["verdict"] == "WARN" and any(f["rule"] == "missing_scan" for f in pasted["findings"])


def test_triage_endpoints(monkeypatch):
    c = client(monkeypatch)
    r = c.get("/api/triage").json()
    assert len(r["findings"]) == 15 and r["summary"]["open"] == 15
    assert c.get("/api/triage/csv").text.startswith("id,asset,class")
    first = r["findings"][0]
    assert c.post("/api/triage/decide", json={"finding": "TR-99", "action": "close", "evidence": "x"}).status_code == 404
    bad = c.post("/api/triage/decide", json={"finding": first["id"], "action": "close", "evidence": ""}).json()
    assert bad["ok"] is False
    good = c.post("/api/triage/decide", json={"finding": first["id"], "action": "close",
                                              "evidence": "fixed in release 42"}).json()
    assert good["ok"] is True
    roll = c.post("/api/triage/rollup", json={"decisions": {first["id"]: good["decision"]}}).json()
    assert roll["closed"] == 1 and roll["errors"] == []
    note = c.post("/api/triage/note", json={"model": False, "decisions": {}}).json()
    assert "findings:" in note["text"].lower() and note["source"].startswith("rules-written note")


def test_eval_endpoint(monkeypatch):
    c = client(monkeypatch)
    assert c.get("/api/eval").json()["passed"] is True


def test_model_text_with_invented_number_is_rejected(monkeypatch):
    c = client(monkeypatch)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: Reply("This service has 9999 open gaps."))
    out = c.post("/api/register/uplink-gateway/note", json={"model": True}).json()
    assert "9999" not in out["text"] and "rejected" in out["source"]


def test_model_text_with_computed_numbers_is_kept_and_labelled(monkeypatch):
    c = client(monkeypatch)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    offline = c.post("/api/register/uplink-gateway/note", json={"model": False}).json()["text"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: Reply(offline, "fallback", "small CPU model"))
    out = c.post("/api/register/uplink-gateway/note", json={"model": True}).json()
    assert out["text"] == offline and out["source"] == "shared CPU model (short answers)"


def test_model_free_tier_label(monkeypatch):
    c = client(monkeypatch)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    offline = c.post("/api/design/note", json={"sample": "telemetry_v2", "model": False}).json()["text"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: Reply(offline, "free", "free hosted model"))
    out = c.post("/api/design/note", json={"sample": "telemetry_v2", "model": True}).json()
    assert out["source"] == "free hosted model" and out["text"] == offline


def test_no_gateway_means_offline_label(monkeypatch):
    c = client(monkeypatch)
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = c.post("/api/design/note", json={"sample": "command_edge_v2", "model": True}).json()
    assert out["source"] == "rules-written note (no model configured)"


def test_input_validation_on_bodies(monkeypatch):
    c = client(monkeypatch)
    assert c.post("/api/assess/kill", json={"session": "x" * 100}).status_code == 422
    assert c.post("/api/triage/decide", json={"finding": "TR-01", "action": "close", "days": 999}).status_code == 422
