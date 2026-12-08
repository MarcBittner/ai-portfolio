import pytest

from agent_pipeline import plan
from agent_pipeline.checks import assess
from agent_pipeline.files import clean_repo
from agent_pipeline.repos import get_repo

R = "reference-agent-service"


def state(repo=R):
    return plan.RepoState(get_repo(repo))


def test_blast_numbers_are_exact():
    f = get_repo(R)
    full = plan.make_proposal(f, "MOD-CONSUME")
    assert full["blast"]["instances"] == 33 and full["blast"]["blocked"] and full["slice"] == ["dev"]
    dev = plan.make_proposal(f, "MOD-CONSUME", ["dev"])
    assert dev["blast"]["instances"] == 11 and not dev["blast"]["blocked"]
    assert plan.make_proposal(f, "MOD-IAM")["blast"]["instances"] == 3
    assert plan.make_proposal(f, "CI-PIN")["blast"]["instances"] == 0


def test_added_resource_counts_per_workspace():
    from agent_pipeline.checks import BY_ID
    f = clean_repo()
    BY_ID["MON-ALARMS"].mutate(f)
    p = plan.make_proposal(f, "MON-ALARMS")
    assert p["blast"]["plan"]["add"] == 3 and p["blast"]["instances"] == 3


def test_blocked_proposal_cannot_be_approved_or_applied():
    st = state()
    p = plan.propose(st, "MOD-CONSUME", None, {"text": "", "source": ""})
    assert p["state"] == "blocked"
    with pytest.raises(plan.Forbidden):
        plan.approve(st, p["id"], "reviewer")
    with pytest.raises(plan.Conflict):
        plan.apply(st, p["id"])


def test_apply_requires_approval_and_changes_the_repo():
    st = state()
    p = plan.propose(st, "MOD-IAM", None, {"text": "", "source": ""})
    with pytest.raises(plan.Conflict, match="approval required"):
        plan.apply(st, p["id"])
    assert assess(st.files)["score"] == 52
    plan.approve(st, p["id"], "reviewer")
    r = plan.apply(st, p["id"])
    assert r["audit"]["score_before"] == 52 and r["audit"]["score_after"] == 64
    assert r["audit"]["finding_cleared"] and r["audit"]["introduced"] == []
    assert len(r["audit"]["diff_sha256"]) == 64


def test_sliced_rollout_reaches_full_score_in_three_steps():
    st = state()
    for cid in ("MOD-IAM", "CI-OIDC", "CI-PIN", "AUTH-ALG"):
        p = plan.propose(st, cid, None, {"text": "", "source": ""})
        plan.approve(st, p["id"], "r")
        plan.apply(st, p["id"])
    for ws in ("dev", "staging", "prod"):
        p = plan.propose(st, "MOD-CONSUME", [ws], {"text": "", "source": ""})
        assert p["state"] == "proposed"
        plan.approve(st, p["id"], "r")
        plan.apply(st, p["id"])
    a = assess(st.files)
    assert a["score"] == 100 and a["deploy_ready"] and len(st.audit) == 7


def test_stale_proposal_is_refused():
    st = state()
    a = plan.propose(st, "MOD-IAM", None, {"text": "", "source": ""})
    b = plan.propose(st, "MOD-IAM", None, {"text": "", "source": ""})
    plan.approve(st, a["id"], "r")
    plan.approve(st, b["id"], "r")
    plan.apply(st, a["id"])
    with pytest.raises(plan.Conflict, match="changed since"):
        plan.apply(st, b["id"])


def test_approver_required_and_scope_validated():
    st = state()
    p = plan.propose(st, "MOD-IAM", None, {"text": "", "source": ""})
    with pytest.raises(ValueError):
        plan.approve(st, p["id"], "  ")
    with pytest.raises(ValueError):
        plan.make_proposal(st.files, "MOD-IAM", ["dev"])


def test_rank_orders_by_severity_then_blast():
    r = plan.rank(get_repo(R))
    assert [x["severity"] for x in r] == ["high", "high", "high", "medium", "medium"]
    assert r[-1]["check"] == "MOD-CONSUME" and r[-1]["blocked"]
