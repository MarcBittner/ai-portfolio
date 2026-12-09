import pytest

from filing_authz import audit, gate, planner, world
from filing_authz import policy as pol

P = pol.default_policy()


def test_every_labelled_case_holds():
    assert gate.run_cases(P)["failures"] == []


def test_nobody_reaches_another_company():
    for user, _, filing in pol.all_grants(P):
        assert P["users"][user]["tenant"] == world.FILINGS[filing]["tenant"]


def test_agent_never_exceeds_its_user():
    grants = pol.all_grants(P)
    for agent in P["agents"]:
        for user in P["users"]:
            for action in world.ACTIONS:
                for filing in world.FILINGS:
                    if pol.check(P, user, action, filing, agent)["decision"] != "deny":
                        assert (user, action, filing) in grants


def test_approver_must_be_a_second_person_with_the_right():
    args = ("filing.submit", "NW-NY-Q3")
    assert pol.check_approver(P, "maya", "maya", *args)["rule"] == "SECOND-PERSON"
    assert pol.check_approver(P, "lee", "maya", *args)["rule"] == "LIMIT"
    assert pol.check_approver(P, "ana", "maya", *args)["decision"] == "allow"


@pytest.mark.parametrize("change,passes", [
    ("preparers-submit", False), ("support-agent-prepare", False), ("jon-germany", False),
    ("lee-texas", False), ("preparer-certificates", True),
])
def test_gate(change, passes):
    r = gate.review(change)
    assert r["passes"] is passes
    assert r["new_grants"]


def test_audit_chain_detects_an_edit_and_a_removal():
    log = []
    for d in ("allow", "deny", "allow"):
        audit.append(log, decision=d)
    assert audit.verify(log)["ok"]
    edited = [dict(e) for e in log]
    edited[1]["decision"] = "allow"
    assert audit.verify(edited)["broken_at"] == 2
    assert audit.verify([log[0], log[2]])["broken_at"] == 2


def test_model_reply_is_filtered_to_known_calls():
    reply = 'sure: [{"action":"filing.read","filing":"NW-CA-Q3"},{"action":"db.drop","filing":"NW-CA-Q3"},{"action":"filing.read","filing":"ZZ"}]'
    assert planner.parse_plan(reply) == [{"action": "filing.read", "filing": "NW-CA-Q3"}]
    assert planner.parse_plan("no idea") == []
