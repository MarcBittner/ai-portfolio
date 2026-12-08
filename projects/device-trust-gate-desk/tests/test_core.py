import pytest

from device_gate import checks, remediate, tf
from device_gate.evaluate import evaluate
from device_gate.gate import GateError, Tenant, verify_chain
from device_gate.truth import REAL, SIGNINS


def test_scanner_alone_reports_the_lookalikes():
    res = Tenant().run_scan(False)
    assert len(res) == 14


def test_verifier_drops_leave_and_valid_exception_and_keeps_expired_one():
    res = {(f["device"], f["check"]): f for f in Tenant().run_scan(True)}
    assert res[("d12", "checkin")]["verdict"] == "rejected" and "leave" in res[("d12", "checkin")]["reason"]
    assert res[("d14", "edr")]["verdict"] == "rejected" and "EX-12" in res[("d14", "edr")]["reason"]
    assert res[("d15", "encryption")]["verdict"] == "verified" and "expired" in res[("d15", "encryption")]["reason"]


def test_verified_set_equals_labelled_truth():
    res = Tenant().run_scan(True)
    got = {(f["device"], f["check"]) for f in res if f["verdict"] == "verified"}
    assert got == {(d, c) for d, cs in REAL.items() for c in cs}


@pytest.mark.parametrize("user,app,want", SIGNINS)
def test_signin_decisions(user, app, want):
    assert checks.decide(Tenant().t, user, app)["decision"] == want


def test_unassigned_app_and_unknown_user():
    t = Tenant().t
    assert checks.decide(t, "dana.reyes", "crm")["decision"] == "block"
    with pytest.raises(KeyError):
        checks.decide(t, "nobody", "crm")


def test_unmanaged_device_only_reports_enrolment():
    assert list(checks.raw_status(Tenant().device("d16"))) == ["managed"]


def test_ticket_priority_sla_and_mdm_specific_action():
    t = Tenant()
    t.run_scan()
    tk = next(x for x in t.tickets.values() if x["device"] == "d02")
    assert tk["priority"] == "P1" and tk["sla_days"] == 3 and tk["sox"]
    assert any("Jamf" in i["action"] and "14.6" in i["action"] for i in tk["items"])
    tk7 = next(x for x in t.tickets.values() if x["device"] == "d07")
    assert any("Intune" in i["action"] for i in tk7["items"]) and tk7["priority"] == "P2"


def test_scan_twice_opens_no_duplicate_tickets():
    t = Tenant()
    t.run_scan()
    n = len(t.tickets)
    t.run_scan()
    assert len(t.tickets) == n == 8


def test_note_validator():
    t = Tenant()
    t.run_scan()
    tk = next(x for x in t.tickets.values() if x["device"] == "d04")
    assert remediate.validate_note(remediate.template_note(tk), tk) is None
    assert "did not fail" in remediate.validate_note("Please install the EDR sensor soon.", tk)
    assert "number" in remediate.validate_note("Your disk encryption will be fixed in 3 days.", tk)
    assert "link" in remediate.validate_note("Fix your disk encryption at https://x.example now.", tk)


def test_terraform_contains_minimum_versions():
    out = tf.render()
    assert 'os_version           = "14.6"' in out and "10.0.22631" in out
    assert out.count("resource ") == 4


def test_eval_gate_passes():
    r = evaluate()
    assert r["pass"] and r["without_verifier"]["precision"] < 1.0


def test_audit_chain_detects_tamper():
    t = Tenant()
    t.run_scan()
    assert verify_chain(t.audit)
    t.audit[0]["detail"] = "edited"
    assert not verify_chain(t.audit)


def test_approval_flips_decision_and_is_audited():
    t = Tenant()
    t.run_scan()
    tk = next(x for x in t.tickets.values() if x["owner"] == "omar.haddad")
    assert t.signin("omar.haddad", "ledger-close")["decision"] == "block"
    done = t.decide_ticket(tk["id"], "priya.nair", "approve", "CHG-9")
    assert done["state"] == "closed" and done["result"]["after"]["ledger-close"] == "allow"
    assert t.audit[-1]["action"] == "approve" and verify_chain(t.audit)


@pytest.mark.parametrize("who,choice,ref,status", [
    ("omar.haddad", "approve", "CHG-1", 403),
    ("random.person", "approve", "CHG-1", 403),
    ("priya.nair", "approve", "", 400),
    ("priya.nair", "maybe", "CHG-1", 400),
])
def test_gate_refusals(who, choice, ref, status):
    t = Tenant()
    t.run_scan()
    tk = next(x for x in t.tickets.values() if x["owner"] == "omar.haddad")
    with pytest.raises(GateError) as e:
        t.decide_ticket(tk["id"], who, choice, ref)
    assert e.value.status == status and tk["state"] == "open"


def test_closed_ticket_cannot_be_decided_twice():
    t = Tenant()
    t.run_scan()
    tid = next(iter(t.tickets))
    t.decide_ticket(tid, "priya.nair", "defer", "")
    with pytest.raises(GateError) as e:
        t.decide_ticket(tid, "priya.nair", "approve", "CHG-1")
    assert e.value.status == 409


def test_audit_mode_allows_and_enforce_blocks():
    t = Tenant()
    r = t.signin("tom.becker", "source-code")
    assert r["decision"] == "block" and r["effective"] == "allow" and "audit mode" in r["note"]
    t.set_mode("it.manager", "enforce", "CHG-2")
    assert t.signin("tom.becker", "source-code")["effective"] == "block"


def test_only_manager_switches_enforcement():
    t = Tenant()
    with pytest.raises(GateError):
        t.set_mode("priya.nair", "enforce", "CHG-2")
    with pytest.raises(GateError):
        t.set_mode("it.manager", "enforce", "")


def test_enforcement_simulation_counts_add_up():
    s = Tenant().simulate_enforcement()
    assert sum(s["counts"].values()) == s["total"] and "omar.haddad:ledger-close" in s["sox_blocked"]


def test_webhook_idempotent_and_closes():
    t = Tenant()
    assert t.webhook("d04", "noncompliant")["result"] == "opened"
    assert t.webhook("d04", "noncompliant")["result"] == "duplicate"
    assert t.webhook("d10", "noncompliant")["result"] == "no verified finding"
    assert t.webhook("d04", "compliant")["result"] == "no-op"
    tid = next(iter(t.tickets))
    t.decide_ticket(tid, "priya.nair", "approve", "CHG-3")
    assert t.webhook("d04", "compliant")["result"] == "no-op"


def test_evidence_bundle_hash():
    t = Tenant()
    t.run_scan()
    e = t.evidence()
    assert e["audit_chain_ok"] and len(e["sha256"]) == 64


def test_model_reply_that_names_a_passing_check_is_rejected(monkeypatch):
    t = Tenant()
    t.run_scan()
    tk = next(x for x in t.tickets.values() if x["device"] == "d04")
    monkeypatch.setattr(remediate.llm, "chat", lambda *a, **k: {
        "text": "Please reinstall your EDR sensor today.", "tier": "fallback", "label": "small model"})
    out = remediate.draft_note(tk)
    assert out["tier"] == "offline" and "rejected" in out["label"]
    monkeypatch.setattr(remediate.llm, "chat", lambda *a, **k: {
        "text": "IT will turn on disk encryption for you remotely. Keep the laptop online.",
        "tier": "fallback", "label": "small model"})
    assert remediate.draft_note(tk)["tier"] == "fallback"
