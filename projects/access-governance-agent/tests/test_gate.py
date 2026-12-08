import copy

import pytest

from access_gov.agent import Run
from access_gov.campaign import Campaign
from access_gov.gate import Audit, GateError


@pytest.fixture
def run():
    r = Run(delay=0)
    r.execute()
    return r


def item(run, cls, loc=None):
    f = next(x for x in run.reported() if x["cls"] == cls and (loc is None or x["loc"] == loc))
    return f, run.campaign.items[f["id"]], run.gate.proposals[run.campaign.items[f["id"]]["proposal"]]


def test_campaign_has_one_item_per_reported_finding(run):
    assert len(run.campaign.items) == 12 and run.campaign.progress()["decided"] == 0


def test_reviewer_is_manager_or_active_owner_never_self(run):
    f, it, _ = item(run, "terminated-active")
    assert it["reviewer"] == "k.adeyemi"
    _, it, _ = item(run, "orphaned", "g21")
    assert it["reviewer"] == "r.chen"
    _, it, _ = item(run, "excessive", "g16")
    assert it["reviewer"] == "h.tanaka"


def test_wrong_reviewer_is_refused(run):
    f, it, _ = item(run, "dormant", "g05")
    with pytest.raises(GateError) as e:
        run.campaign.decide(f["id"], "m.santos", "revoke")
    assert e.value.status == 403


def test_revoke_applies_and_is_audited(run):
    f, it, p = item(run, "dormant", "g05")
    assert "g05" in run.dir.grants and "g05" not in run.dir.revoked
    run.campaign.decide(f["id"], it["reviewer"], "revoke", "unused for 241 days")
    assert "g05" in run.dir.revoked and p["status"] == "applied"
    assert [e["action"] for e in run.gate.audit.entries[-2:]] == ["approve", "apply"]
    assert run.campaign.progress()["decided"] == 1


def test_live_workload_needs_acknowledgement(run):
    f, it, p = item(run, "orphaned", "g21")
    assert p["simulation"]["requires_ack"] and p["simulation"]["would_deny_30d"] > 0
    with pytest.raises(GateError) as e:
        run.campaign.decide(f["id"], it["reviewer"], "revoke")
    assert e.value.status == 409 and "g21" not in run.dir.revoked
    run.campaign.decide(f["id"], it["reviewer"], "revoke", ack=True)
    assert "g21" in run.dir.revoked


def test_narrow_keeps_only_used_permissions(run):
    f, it, p = item(run, "excessive", "g16")
    assert p["action"] == "narrow" and p["keep"] == ["crm.read"]
    assert p["simulation"]["would_deny_30d"] == 0
    run.campaign.decide(f["id"], it["reviewer"], "revoke")
    assert run.dir.grants["g16"]["perms"] == ["crm.read"]


def test_keep_records_an_exception_and_changes_nothing(run):
    f, it, p = item(run, "dormant", "g12")
    run.campaign.decide(f["id"], it["reviewer"], "keep", "migration in progress")
    assert p["status"] == "rejected" and "g12" not in run.dir.revoked
    with pytest.raises(GateError):
        run.campaign.decide(f["id"], it["reviewer"], "revoke")


def test_sod_proposes_removing_the_approval_half(run):
    _, _, p = item(run, "sod")
    assert p["grant"] == "g19" and p["action"] == "revoke"


def test_audit_chain_detects_tampering(run):
    f, it, _ = item(run, "dormant", "g05")
    run.campaign.decide(f["id"], it["reviewer"], "revoke")
    entries = copy.deepcopy(run.gate.audit.entries)
    assert Audit.verify(entries)
    entries[1]["detail"] = "edited after the fact"
    assert not Audit.verify(entries)


def test_evidence_bundle_is_complete_and_verifiable(run):
    f, it, _ = item(run, "dormant", "g05")
    run.campaign.decide(f["id"], it["reviewer"], "revoke")
    b = run.campaign.bundle()
    assert b["chain_ok"] and b["evidence_replayed"] and len(b["items"]) == 12 and len(b["sha256"]) == 64
    assert b["chain_head"] == run.gate.audit.head()
    assert b["sha256"] == Campaign.bundle(run.campaign)["sha256"]
    md = run.campaign.markdown()
    assert "Bundle sha256" in md and "F01" in md


def test_nobody_approves_their_own_access(run):
    f, it, p = item(run, "dormant", "g12")
    with pytest.raises(GateError) as e:
        run.gate.decide(p["id"], "m.okafor", "approve")
    assert e.value.status == 403
