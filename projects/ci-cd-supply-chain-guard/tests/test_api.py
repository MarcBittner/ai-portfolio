import time

from supplychain import narrate


def _wait(client, rid):
    for _ in range(100):
        s = client.get(f"/api/runs/{rid}").json()
        if s["status"] != "running":
            return s
        time.sleep(0.1)
    return s


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    r = client.get("/")
    assert r.status_code == 200 and "Run scan" in r.text


def test_estate_inventory_and_scope(client):
    d = client.get("/api/estate").json()
    assert "scope-tenant-workloads" not in d["in_scope"] and len(d["inventory"]) == 7


def test_run_poll_result_and_finding_detail(client):
    rid = client.post("/api/runs", json={}).json()["id"]
    assert _wait(client, rid)["status"] == "complete"
    res = client.get(f"/api/runs/{rid}/result").json()
    assert len(res["findings"]) == 12 and res["work_queue"]
    f = client.get(f"/api/findings/CI-01?run={rid}").json()
    assert f["severity"] == "critical" and f["verified"]


def test_kill_endpoint_stops_a_run(client):
    rid = client.post("/api/runs", json={}).json()["id"]
    client.post(f"/api/runs/{rid}/kill")
    assert _wait(client, rid)["status"] == "killed"


def test_probe_endpoint_blocks_out_of_scope(client):
    r = client.post("/api/probe", json={"tool": "tenant_workloads", "scope": "scope-tenant-workloads"}).json()
    assert r["allowed"] is False and r["code"] == "out_of_scope"
    w = client.post("/api/probe", json={"tool": "rotate_secret", "scope": "scope-pipeline"}).json()
    assert w["code"] == "read_only"


def test_evidence_pack_json_and_markdown(client):
    p = client.get("/api/evidence-pack").json()
    assert p["counts"]["failing"] == 6 and p["all_reread_match"]
    md = client.get("/api/evidence-pack.md")
    assert md.status_code == 200 and "## CC8.1" in md.text and "IOSFODNN7EXAMPLE" not in md.text


def test_ask_and_controls(client):
    a = client.post("/api/ask", json={"question": "Are the artifacts you ship signed?"}).json()
    assert "PROV-01" in a["citations"] and a["tier"] == "offline"
    rows = {c["id"]: c for c in client.get("/api/controls").json()["controls"]}
    assert rows["CC6.6"]["status"] == "failing" and rows["CC7.2"]["status"] == "passing"
    assert rows["CC9.2"]["status"] == "not assessed"


def test_change_gate_over_http(client):
    assert len(client.get("/api/changes").json()["changes"]) == 3
    r = client.post("/api/changes/CHG-101/decide", json={"approver": "human:ines", "decision": "approve"}).json()
    assert not r["ok"] and r["code"] == "blocked_precondition"
    body = {"decision": "approve", "assume_fixed": True}
    assert client.post("/api/changes/CHG-101/decide", json={**body, "approver": "human:ines"}).json()["ok"]
    r = client.post("/api/changes/CHG-101/decide", json={**body, "approver": "human:omar"}).json()
    assert r["change"]["status"] == "approved"
    e = client.post("/api/changes/CHG-101/execute", json={"assume_fixed": True}).json()
    assert e["code"] == "simulated" and e["change"]["status"] == "executed (simulated)"
    assert client.post("/api/changes/reset").json()["reset"]
    assert client.get("/api/changes/CHG-101").json()["status"] == "awaiting approval"
    assert client.get("/api/changes/NOPE").status_code == 404


def test_explain_labels_template_when_no_gateway(client):
    f = client.get("/api/findings/SEC-01?explain=true").json()
    assert f["explanation"]["source"] == "template" and f["explanation"]["tier"] == "offline"
    c = client.get("/api/changes/CHG-102?explain=true").json()
    assert c["summary"]["source"] == "template"


def test_model_text_that_states_a_level_is_discarded(monkeypatch):
    f = {"title": "t", "control": "CC6.1", "why": "w", "fix": "x", "evidence": [{"excerpt": "e"}]}
    out = {"text": "This is critical.", "tier": "fallback", "label": "small", "model": "m", "ms": 1}
    monkeypatch.setattr(narrate.llm, "chat", lambda *a, **k: out)
    assert narrate.explain(f)["source"] == "template"
    monkeypatch.setattr(narrate.llm, "chat", lambda *a, **k: dict(out, text="Keys leak; rotate them."))
    assert narrate.explain(f)["source"] == "model"
    tm = {"title": "t", "threats": [{"category": "Spoofing", "threat": "x"}]}
    monkeypatch.setattr(narrate.llm, "chat", lambda *a, **k: dict(out, text="The security team should approve."))
    assert narrate.summarise_change(tm)["source"] == "template"
