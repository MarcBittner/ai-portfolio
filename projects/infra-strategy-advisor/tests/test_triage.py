import pytest

from stratadv import actions as ac
from stratadv import triage as tg


@pytest.mark.parametrize("case", list(tg.CASES.values()), ids=lambda c: c["id"])
def test_every_case_gets_its_label(case):
    res = tg.investigate(case)
    assert res["cause"] == case["label"]
    assert [h["cause"] for h in res["hypotheses"] if h["supported"]] == [case["label"]]
    assert all(tg.resolve(case, r) for r in res["evidence"])


def test_conflicting_signals_escalate():
    case = dict(tg.CASES["INC-201"])
    case["signals"] = {**case["signals"], "sts_denied_pct": 90, "sa_changed_recent": True}
    assert tg.investigate(case)["cause"] == "unknown"


def test_quiet_signals_escalate():
    case = dict(tg.CASES["INC-201"])
    case["signals"] = tg._base()
    assert tg.investigate(case)["cause"] == "unknown"


def test_maintenance_proposes_nothing():
    with pytest.raises(ac.ActionError):
        ac.propose("INC-213")


def test_identity_change_needs_security_approver():
    ac.PROPOSALS.clear()
    p = ac.propose("INC-205")
    with pytest.raises(ac.ActionError, match="security-oncall"):
        ac.decide(p["id"], "approve", "platform-oncall")
    assert ac.decide(p["id"], "approve", "security-oncall")["status"] == "approved"
    with pytest.raises(ac.ActionError, match="already"):
        ac.decide(p["id"], "reject", "security-oncall")


def test_capacity_cap_blocks_approval():
    ac.PROPOSALS.clear()
    p = ac.propose("INC-201")
    ac.PROPOSALS[p["id"]]["args"]["to"] = 99
    with pytest.raises(ac.ActionError, match="cap"):
        ac.decide(p["id"], "approve", "platform-oncall")


def test_unknown_approver_and_proposal():
    with pytest.raises(ac.ActionError):
        ac.decide("ACT-999", "approve", "platform-oncall")
    p = ac.propose("INC-203")
    with pytest.raises(ac.ActionError, match="unknown approver"):
        ac.decide(p["id"], "approve", "someone")
