import time

from baseline import narrate


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    r = client.get("/")
    assert r.status_code == 200 and "Run baseline" in r.text


def test_estate_inventory_and_scope(client):
    d = client.get("/api/estate").json()
    assert "acct-ledger-core" not in d["in_scope"] and len(d["inventory"]) == 8


def test_run_poll_result_and_finding_detail(client):
    rid = client.post("/api/runs", json={}).json()["id"]
    for _ in range(100):
        s = client.get(f"/api/runs/{rid}").json()
        if s["status"] != "running":
            break
        time.sleep(0.1)
    assert s["status"] == "complete"
    res = client.get(f"/api/runs/{rid}/result").json()
    assert len(res["findings"]) == 12 and res["work_queue"]
    f = client.get(f"/api/findings/IAM-01?run={rid}").json()
    assert f["severity"] == "critical" and f["verified"]


def test_kill_endpoint_stops_a_run(client):
    rid = client.post("/api/runs", json={}).json()["id"]
    client.post(f"/api/runs/{rid}/kill")
    for _ in range(100):
        s = client.get(f"/api/runs/{rid}").json()
        if s["status"] != "running":
            break
        time.sleep(0.1)
    assert s["status"] == "killed"


def test_probe_endpoint_blocks_out_of_scope(client):
    r = client.post("/api/probe", json={"tool": "tf_resources", "account": "acct-ledger-core"}).json()
    assert r["allowed"] is False and r["code"] == "out_of_scope"
    w = client.post("/api/probe", json={"tool": "apply_fix", "account": "acct-sandbox-prod"}).json()
    assert w["code"] == "read_only"


def test_ask_and_controls(client):
    a = client.post("/api/ask", json={"question": "Are laptops encrypted?"}).json()
    assert "MDM-01" in a["citations"] and a["tier"] == "offline"
    rows = {c["id"]: c for c in client.get("/api/controls").json()["controls"]}
    assert rows["CC6.2"]["status"] == "failing" and rows["CC9.2"]["status"] == "not assessed"


def test_explain_labels_template_when_no_gateway(client):
    f = client.get("/api/findings/DATA-01?explain=true").json()
    assert f["explanation"]["source"] == "template" and f["explanation"]["tier"] == "offline"


def test_model_text_that_states_a_severity_is_discarded(monkeypatch):
    f = {"title": "t", "control": "CC6.1", "why": "w", "fix": "x", "evidence": [{"excerpt": "e"}]}
    out = {"text": "This is critical.", "tier": "fallback", "label": "small", "model": "m", "ms": 1}
    monkeypatch.setattr(narrate.llm, "chat", lambda *a, **k: out)
    assert narrate.explain(f)["source"] == "template"
    monkeypatch.setattr(narrate.llm, "chat", lambda *a, **k: dict(out, text="Keys leak; rotate them."))
    assert narrate.explain(f)["source"] == "model"
