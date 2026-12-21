import pytest

from opsdesk import domain
from opsdesk.domain import BY_CHANGE, BY_DISPUTE, Rejected


def test_must_handoff_not_counted_against_containment():
    s = domain.scorecard(domain.contacts())
    for ch in s["channels"].values():
        assert ch["containment"] > ch["raw_containment"]
        assert ch["containable"] < ch["contacts"]


def test_gate_verdicts():
    assert [domain.gate(c)["verdict"] for c in domain.CHANGES] == ["promote", "rollback", "hold", "rollback"]


def test_handoff_miss_rolls_back_even_when_containment_rises():
    c = BY_CHANGE["c2"]
    assert c["cand"]["containment"] > c["base"]["containment"]
    assert domain.gate(c)["verdict"] == "rollback"


def test_few_replays_cannot_roll_back():
    with pytest.raises(Rejected):
        domain.verify_change(BY_CHANGE["c3"], {"verdict": "rollback"})


def test_promote_steps_climb_one_rung():
    assert domain.gate(BY_CHANGE["c1"])["plan"][0] == "Raise canary weight 5% -> 25%"


@pytest.mark.parametrize("b", domain.BAD_CHANGE_PROPOSALS)
def test_bad_change_proposals_rejected(b):
    with pytest.raises(Rejected):
        domain.verify_change(BY_CHANGE[b["change"]], b["proposal"])


@pytest.mark.parametrize("b", domain.BAD_ROUTE_PROPOSALS)
def test_bad_routes_rejected(b):
    with pytest.raises(Rejected):
        domain.verify_route(BY_DISPUTE[b["dispute"]], b["proposal"])


def test_routes():
    assert [domain.route(d)["route"] for d in domain.DISPUTES] == ["automate_with_approval", "automate_with_approval", "person_only", "request_evidence", "engineering"]


def test_clock():
    r = domain.route(BY_DISPUTE["d4"])
    assert r["days_left"] == 3 and r["urgent"]
