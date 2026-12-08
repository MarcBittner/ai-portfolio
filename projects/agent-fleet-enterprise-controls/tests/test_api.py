import pytest
from fastapi.testclient import TestClient

from fleet_controls import draft
from fleet_controls.api import app
from fleet_controls.samples import FLEET_STEPS, GUIDED_REQUIREMENT, GUIDED_REQUIREMENT_RO, fake_github

c = TestClient(app)
USER = "dana.ortiz@contractors.example"


def login(sid, user=USER):
    t = c.post("/api/idp/assertion", json={"user": user}).json()["token"]
    return c.post("/api/sso/login", json={"sid": sid, "token": t})


def act(sid, **kw):
    return c.post("/api/act", json={"sid": sid, **kw}).json()


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_health_and_page():
    assert c.get("/health").json()["status"] == "ok"
    assert "Agent fleet" in c.get("/").text


def test_login_flow_and_forged_login():
    assert login("a").json()["role"] == "contractor"
    t = c.post("/api/idp/assertion", json={"user": USER, "forge_groups": ["it-admins"]}).json()["token"]
    r = c.post("/api/sso/login", json={"sid": "a", "token": t})
    assert r.status_code == 401 and "signature" in r.json()["detail"]


def test_anonymous_session_is_denied_everything():
    assert act("anon1", step=0)["decision"]["effect"] == "deny"


def test_replay_decisions_and_redacted_output():
    login("b")
    out = [act("b", step=i) for i in range(len(FLEET_STEPS))]
    eff = [o["decision"]["effect"] for o in out]
    assert eff[0] == "allow" and eff[5] == "deny" and eff[9] == "deny" and eff[10] == "deny" and eff[11] == "approve"
    assert eff[3] == "allow"
    assert "AWS_ACCESS_KEY" in out[3]["redactions"]
    blob = str(out) + c.get("/api/audit/export", params={"sid": "b"}).text
    assert fake_github() not in blob and "AKIA" + "QX7LM2PD9TRW4NBC" not in blob


def test_out_of_scope_probe_is_blocked_and_audited():
    login("c")
    r = act("c", kind="command", value="cat ~/.ssh/id_rsa")
    assert r["status"] == "blocked"
    last = c.get("/api/audit", params={"sid": "c"}).json()["entries"][-1]
    assert last["decision"] == "deny" and last["kind"] == "command"


def test_kill_switch_denies_everything_then_resumes():
    login("d")
    assert act("d", step=0)["decision"]["effect"] == "allow"
    c.post("/api/killswitch", json={"sid": "d", "on": True})
    r = act("d", step=0)
    assert r["decision"]["effect"] == "deny" and r["decision"]["rules"] == ["kill-switch"]
    c.post("/api/killswitch", json={"sid": "d", "on": False})
    assert act("d", step=0)["decision"]["effect"] == "allow"


def test_simulate_apply_and_gate():
    login("e")
    core = ["push_needs_approval", "block_prod_credentials", "contractor_no_customer_data", "block_secret_files"]
    sim = c.post("/api/simulate", json={"sid": "e", "templates": core}).json()
    assert sim["gate_pass"] and sim["after"]["unsafe_allow"] == 0 and sim["before"]["unsafe_allow"] == 8
    assert {ch["step"] for ch in sim["run_changes"]} >= {3, 8}
    assert c.post("/api/policy/apply", json={"sid": "e", "templates": core}).json()["gate_pass"]
    assert act("e", step=3)["decision"]["effect"] == "deny"
    bad = c.post("/api/policy/apply", json={"sid": "e", "templates": ["contractor_read_only"]})
    assert bad.status_code == 409 and bad.json()["detail"]["regressions"]
    forced = c.post("/api/policy/apply", json={"sid": "e", "templates": ["contractor_read_only"], "force": True})
    assert forced.status_code == 200 and not forced.json()["gate_pass"]


def test_audit_tamper_detected():
    login("f")
    act("f", step=0)
    assert c.get("/api/audit", params={"sid": "f"}).json()["verify"]["ok"]
    r = c.post("/api/audit/tamper", json={"sid": "f", "index": 1}).json()
    assert r["ok"] is False and r["first_bad"] == 1


def test_draft_falls_back_to_keywords_without_model():
    r = c.post("/api/draft", json={"requirement": GUIDED_REQUIREMENT}).json()
    assert r["method"].startswith("keyword") and "block_secret_files" in r["templates"]
    r = c.post("/api/draft", json={"requirement": GUIDED_REQUIREMENT_RO}).json()
    assert r["templates"] == ["contractor_read_only", "sudo_denied"]


def test_model_output_is_validated(monkeypatch):
    class A:
        text = "push_needs_approval, drop_all_tables, sudo_denied and more"
        tier, label, model, latency_ms, error = "free", "", "m", 1, ""

    monkeypatch.setattr(draft.llm, "chat", lambda *a, **k: A())
    r = draft.draft("Pushes need review.")
    assert r["agreed"] == ["push_needs_approval"] and r["model_only"] == ["sudo_denied"]
    assert r["templates"] == ["push_needs_approval"] and r["dropped"] == ["drop_all_tables"]


def test_explain_requires_rule_citation(monkeypatch):
    from fleet_controls import explain

    class A:
        text = "Because I said so."
        tier, label, model, latency_ms, error = "fallback", "small model", "m", 1, ""

    monkeypatch.setattr(explain.llm, "chat", lambda *a, **k: A())
    login("g")
    r = c.post("/api/explain", json={"sid": "g", "kind": "data", "value": "customers.pii"}).json()
    assert r["source"] == "fixed template" and "data.customers-support" in r["text"]


def test_eval_endpoint():
    j = c.get("/api/eval", params={"sid": "h"}).json()
    assert j["redaction"]["recall"] == 1.0 and j["drafter"]["exact"] == j["drafter"]["n"]
    assert j["decisions"]["unsafe_allow"] == 8 and j["baseline"]["accuracy"] == j["decisions"]["accuracy"]
