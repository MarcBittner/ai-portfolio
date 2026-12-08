import pytest

from gpu_incident import actions
from gpu_incident.analyse import analyse
from gpu_incident.fixtures import build


def props(kind):
    inc = build(kind, 0)
    return actions.propose(inc.id, inc.job["nodes"], analyse(inc)["findings"][0])


def test_blast_radius_limit():
    assert actions.blast_radius(["n01"])["blocked"] is False
    assert actions.blast_radius([f"n{i:02d}" for i in range(1, 5)])["blocked"] is False
    r = actions.blast_radius([f"n{i:02d}" for i in range(1, 6)])
    assert r["blocked"] and r["capacity_pct"] == 31.2


@pytest.mark.parametrize("kind", ["xid79", "ib_flap", "placement"])
def test_oversized_option_is_blocked_and_not_recommended(kind):
    bad = [p for p in props(kind) if not p.recommended]
    assert bad and all(p.radius["blocked"] for p in bad)


def test_approval_required_before_apply():
    led = actions.Ledger()
    p = props("xid79")
    led.register(p)
    with pytest.raises(PermissionError):
        led.apply(p[0].id)
    led.approve(p[0].id, "alice")
    assert led.apply(p[0].id).state == "applied (simulated)"
    assert [e["event"] for e in led.audit if e["action"] == p[0].id] == ["proposed", "approved", "applied"]


def test_blocked_action_cannot_be_approved():
    led = actions.Ledger()
    p = props("xid79")
    led.register(p)
    blocked = next(x for x in p if x.radius["blocked"])
    with pytest.raises(PermissionError):
        led.approve(blocked.id, "alice")
    with pytest.raises(PermissionError):
        led.apply(blocked.id)


def test_blank_approver_rejected():
    led = actions.Ledger()
    p = props("env")
    led.register(p)
    with pytest.raises(ValueError):
        led.approve(p[0].id, "  ")
