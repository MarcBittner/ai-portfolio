from fastapi.testclient import TestClient

from dagent import electron_audit, runtime, sandbox_plan
from dagent.api import app

c = TestClient(app)


def test_health():
    assert c.get("/health").json()["status"] == "ok"


def test_electron_sample_blocks_release():
    r = electron_audit.audit(electron_audit.SAMPLE)
    ids = {f["id"] for f in r["findings"]}
    assert r["verdict"] == "BLOCK RELEASE"
    assert {"EL-01", "EL-02", "EL-03", "EL-07", "EL-10"} <= ids


def test_hardened_config_passes():
    src = "new BrowserWindow({webPreferences:{nodeIntegration:false,contextIsolation:true,sandbox:true}})\n// Content-Security-Policy default-src 'self'"
    assert electron_audit.audit(src)["verdict"] == "PASS"


def test_sandbox_refuses_shell_wildcard_net_and_persistence():
    p = sandbox_plan.plan(dict(sandbox_plan.SAMPLES["run_script"]) | {"reads": [], "writes": ["C:/Users/*/AppData/Roaming"], "network": ["*"], "children": ["powershell.exe"]})
    assert len(p["refused"]) == 3 and p["child_processes"] == "none"
    assert p["network_rules"] == [{"allow": "none"}]


def test_sandbox_grants_narrow_read():
    p = sandbox_plan.plan({"reads": ["C:/Projects/x/*"], "writes": [], "network": [], "children": []})
    assert p["status"] == "granted as asked" and p["container"]["integrity"] == "Low"


def run(sc):
    rid, r = runtime.Store().start(sc)
    r.advance()
    return r


def test_injection_taints_and_denies_followup():
    r = run("injection")
    kinds = [e["kind"] for e in r.log]
    assert "taint" in kinds and "deny" in kinds
    assert any("untrusted tool output" in e.get("reason", "") for e in r.log)
    assert not any(e["kind"] == "result" and e.get("tool") == "send_email" for e in r.log)


def test_consequential_needs_approval_and_runs_once_approved():
    r = run("consequential")
    assert r.pending is not None
    r.advance(approve=True)
    assert r.log[-1]["kind"] == "end" and any(e["kind"] == "approved" for e in r.log)


def test_decline_blocks_action():
    r = run("consequential")
    r.advance(approve=False)
    assert any(e["kind"] == "deny" and e["reason"] == "user declined" for e in r.log)


def test_secret_redacted_in_log():
    r = run("secret")
    assert "AKIA" not in str(r.log) and any(e["kind"] == "redact" for e in r.log)


def test_tamper_breaks_chain():
    rid = c.post("/api/runs", json={"scenario": "injection"}).json()["id"]
    assert c.post("/api/runs", json={"scenario": "injection"}).json()["audit"]["intact"]
    assert not c.post(f"/api/runs/{rid}/tamper").json()["audit"]["intact"]


def test_unknown_scenario_404():
    assert c.post("/api/runs", json={"scenario": "nope"}).status_code == 404
