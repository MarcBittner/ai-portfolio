import pytest
from fastapi.testclient import TestClient

from signdesk import evaluate, gate, llm, review, rotation, samples, triage
from signdesk.api import app
from signdesk.audit import AuditLog, verify
from signdesk.signer import CHAIN_ID, Refused, Signer, payload


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def req(**kw):
    return {"to": "0xA11CE", "amount_usd": 100, "chain_id": CHAIN_ID, "nonce": 1, **kw}


def fake(monkeypatch, data):
    monkeypatch.setattr(llm, "ask", lambda *a: {"data": data, "tier": "test", "label": "test"})


def test_signature_verifies_and_replay_is_refused():
    s = Signer(AuditLog())
    out = s.sign(req())
    assert out["verified"]
    assert s.accepts(bytes.fromhex(out["signature"]), payload(req(amount_usd=101))) is None
    with pytest.raises(Refused, match="already signed"):
        s.sign(req())


def test_one_approver_twice_is_not_two():
    s = Signer(AuditLog())
    with pytest.raises(Refused):
        s.sign(req(amount_usd=50_000), ["ops-lead", "ops-lead"])
    assert s.sign(req(amount_usd=50_000), ["ops-lead", "treasury"])["verified"]


def test_velocity_limit():
    s = Signer(AuditLog())
    s.sign(req(amount_usd=90_000), ["ops-lead", "treasury"])
    with pytest.raises(Refused) as e:
        s.sign(req(amount_usd=90_000, nonce=2), ["ops-lead", "treasury"])
    assert e.value.code == "velocity"


def test_rotation_keeps_inflight_until_retired():
    s = Signer(AuditLog())
    old = bytes.fromhex(s.sign(req())["signature"])
    assert all(step["inflight_accepted"] for step in rotation.rotate_key(s))
    assert s.current().version == 2 and s.accepts(old, payload(req())) == 1
    assert rotation.retire_old(s) == [1]
    assert s.accepts(old, payload(req())) is None


def test_failed_probe_and_failed_secret_test_change_nothing():
    audit = AuditLog()
    s = Signer(audit)
    assert not rotation.rotate_key(s, fail_probe=True)[-1]["ok"]
    assert s.current().version == 1
    secret = rotation.ApiSecret(audit)
    before = secret.view()["AWSCURRENT"]
    steps = secret.rotate(fail_test=True)
    assert [x["step"] for x in steps][-1] == "testSecret" and all(x["client_ok"] for x in steps)
    assert secret.view()["AWSCURRENT"] == before
    assert secret.rotate()[-1]["step"] == "finishSecret" and secret.view()["AWSPREVIOUS"] == before


def test_revoke_has_no_overlap():
    assert not rotation.revoke_current(Signer(AuditLog()))["old_signature_accepted"]


def test_shipped_baseline_passes_its_own_gate():
    assert gate.run(samples.INFRA) == []


def test_sample_changes():
    got = {k: review.review(v)["verdict"] for k, v in samples.changes().items()}
    assert got == {"debug-signing": "blocked", "quiet-recovery-role": "rules pass", "ci-static-keys": "blocked",
                   "more-replicas": "rules pass"}


def test_model_can_escalate_a_change_only_with_a_real_quote(monkeypatch):
    change = samples.changes()["quiet-recovery-role"]
    fake(monkeypatch, {"matches": False, "line": 'role   = "contractor-recovery"', "why": "new signer"})
    assert review.review(change)["verdict"] == "needs a person"
    fake(monkeypatch, {"matches": False, "line": "invented line here", "why": "x"})
    out = review.review(change)
    assert out["verdict"] == "rules pass" and out["dropped"]


def test_model_cannot_clear_a_blocked_change(monkeypatch):
    fake(monkeypatch, {"matches": True})
    assert review.review(samples.changes()["debug-signing"])["verdict"] == "blocked"


@pytest.mark.parametrize(("proposal", "name", "expected"), [
    ({"action": "no_action", "events": ["E1"]}, "leaked-secret", "rotate_key"),
    ({"action": "revoke_key", "events": ["E1"]}, "routine", "freeze_signing"),
    ({"action": "freeze_signing", "events": ["E99"]}, "routine", "no_action"),
    ({"action": "drop_database", "events": []}, "probing", "freeze_signing"),
])
def test_triage_guard(monkeypatch, proposal, name, expected):
    fake(monkeypatch, proposal)
    out = triage.triage(samples.INCIDENTS[name]["events"])
    assert out["action"] == expected and out["rejected"]


def test_audit_chain_detects_an_edit():
    log = AuditLog()
    log.add("a", x=1)
    log.add("b", x=2)
    assert verify(log.entries) is None
    log.entries[0]["detail"] = {"x": 9}
    assert verify(log.entries) == 1


def test_eval_gate_passes():
    assert evaluate.report()["gate"] == "pass"


def test_api_guided_path():
    c = TestClient(app)
    h = {"x-session": "t"}
    assert c.get("/health").status_code == 200 and c.get("/").status_code == 200
    assert c.post("/api/sign", json={"to": "0xA11CE", "amount_usd": 4000}, headers=h).json()["signed"]
    assert c.post("/api/incident/probing", headers=h).json()["model"]["tier"] == "offline"
    assert c.post("/api/approve", headers=h).json()["state"]["frozen"]
    assert c.post("/api/approve", headers=h).status_code == 409
    assert c.post("/api/sign", json={"to": "0xA11CE", "amount_usd": 1}, headers=h).json()["code"] == "frozen"
    assert c.get("/api/audit?tamper=true", headers=h).json()["broken_at"] == 1
    assert c.get("/api/baseline").json()["findings"] == []
