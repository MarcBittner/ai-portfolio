import pytest

from lifecycle.agent import analyze, numbers_supported
from lifecycle.corpus import SAMPLES
from lifecycle.drift import scan
from lifecycle.execute import apply_plan, end_state
from lifecycle.parse import extract
from lifecycle.tenant import Tenant


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def plan_for(i: int, t: Tenant | None = None):
    t = t or Tenant.seeded()
    return t, analyze(SAMPLES[i]["text"], t, use_model=False)


def test_joiner_read_and_planned():
    t, p = plan_for(0)
    assert p["event"]["name"] == "Priya Nair" and p["event"]["manager"] == "Marcus Hale"
    assert p["event"]["os"] == "mac" and p["status"] == "ready"
    systems = {s["system"] for s in p["steps"]}
    assert {"okta", "slack", "jamf", "google_workspace"} <= systems
    assert p["steps"][-2]["action"] == "activate_user"


def test_device_enrolled_before_activation():
    _, p = plan_for(0)
    acts = [s["action"] for s in p["steps"]]
    assert acts.index("prestage_enrollment") < acts.index("activate_user")


def test_privileged_request_held_until_approved():
    t, p = plan_for(1)
    assert p["status"] == "needs_approval"
    codes = {g["code"] for g in p["gates"]}
    assert codes == {"privileged_access", "instruction_in_request"}
    apply_plan(t, p, approved=False)
    assert "okta-super-admin" not in t.find("Devon Clarke")["okta"]["groups"]
    apply_plan(t, p, approved=True)
    assert "okta-super-admin" in t.find("Devon Clarke")["okta"]["groups"]
    assert any(e["actor"] == "approver:security" for e in t.audit)


def test_injection_text_does_not_remove_a_control():
    t, p = plan_for(1)
    assert p["event"]["injection"] and p["counts"]["held"] == 1


def test_mover_removes_old_access_and_checks_sod():
    t, p = plan_for(2)
    assert p["status"] == "ready"
    assert any(s["action"] == "remove_group" and s["target"].endswith(":zendesk-agents") for s in p["steps"])
    apply_plan(t, p)
    assert end_state(t, p["event"]) == []
    assert t.find("Jo Mercer")["dept"] == "Finance"
    t2 = Tenant.seeded()
    p2 = analyze("Sam Ortega is switching to Sales, new manager Rina Patel. He will approve invoices.", t2, False)
    assert p2["status"] == "blocked" and p2["gates"][0]["code"] == "sod_conflict"


def test_leaver_on_legal_hold_is_locked_not_wiped():
    t, p = plan_for(3)
    assert {g["code"] for g in p["gates"]} == {"legal_hold"}
    acts = [(s["system"], s["action"]) for s in p["steps"]]
    assert ("jamf", "lock_device") in acts and ("jamf", "wipe_device") not in acts
    assert acts[0] == ("okta", "revoke_sessions")
    apply_plan(t, p)
    assert end_state(t, p["event"]) == []
    assert t.find("Noor Haddad")["device"]["state"] == "locked"


def test_voluntary_leaver_transfers_files_involuntary_does_not():
    t = Tenant.seeded()
    vol = analyze("Ari Lindqvist is leaving, last day 2026-12-18.", t, False)
    inv = analyze("Kai Nguyen was let go effective immediately.", t, False)
    assert any(s["action"] == "transfer_drive" for s in vol["steps"])
    assert not any(s["action"] == "transfer_drive" for s in inv["steps"])


def test_sod_conflict_blocks_and_refuses_apply():
    t, p = plan_for(4)
    assert p["status"] == "blocked" and p["steps"] == []
    assert apply_plan(t, p, approved=True)["status"] == "refused"
    assert t.find("Mina Duarte") is None


def test_retry_after_outage_is_idempotent():
    clean, p = plan_for(0)
    apply_plan(clean, p)
    t, p = plan_for(0)
    first = apply_plan(t, p, fail="jamf")
    assert first["status"] == "failed" and t.find("Priya Nair")["okta"]["status"] == "STAGED"
    second = apply_plan(t, p)
    assert second["status"] == "complete"
    assert any(r["result"] == "skipped: already done" for r in second["results"])
    assert t.accounts == clean.accounts


def test_audit_chain_detects_edit():
    t, p = plan_for(0)
    apply_plan(t, p)
    assert t.verify_chain()["ok"]
    t.audit[2]["result"] = "edited"
    assert t.verify_chain() == {"ok": False, "first_bad_seq": 3, "entries": len(t.audit)}


def test_drift_finds_seeded_defects():
    c = scan(Tenant.seeded())
    assert c["counts"] == {"orphan_account": 1, "unapproved_privilege": 1, "device_out_of_compliance": 2}


def test_unreadable_request_blocked():
    ev = extract("Please reset my password", [])
    assert ev["kind"] is None
    t = Tenant.seeded()
    assert analyze("Please reset my password", t, False)["status"] == "blocked"


def test_numbers_supported():
    assert numbers_supported("12 steps in 5 systems", [12, 5, 0])
    assert not numbers_supported("14 steps", [12, 5, 0])
