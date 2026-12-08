import pytest

from awstriage import changes
from awstriage.agent import investigate
from awstriage.fixtures import KINDS, build


def props(kind):
    inc = build(kind, 0)
    return changes.propose(inc.id, investigate(inc)["findings"][0])


@pytest.mark.parametrize("kind", [k for k in KINDS if k != "healthy"])
def test_one_recommended_safe_option_and_one_blocked(kind):
    ps = props(kind)
    rec = [p for p in ps if p.recommended]
    assert len(rec) == 1 and not rec[0].blocked_by
    assert all(p.blocked_by for p in ps if not p.recommended)


def test_world_open_database_port_is_blocked_by_diff_not_label():
    p = props("sg_ingress")[1]
    assert "0.0.0.0/0" in p.blocked_by[0]
    ok = changes.policy([], "+ {FromPort: 443, CidrIp: 0.0.0.0/0}")
    assert ok == []


def test_replacing_shared_resources_is_blocked():
    assert "change window" in changes.policy([{"logical_id": "BankVpn", "type": "AWS::EC2::VPNConnection", "action": "Replace"}], "")[0]
    assert changes.policy([{"logical_id": "ApiCertificate", "type": "AWS::CertificateManager::Certificate", "action": "Replace"}], "") == []


def test_removing_managed_waf_rules_and_plaintext_listener_blocked():
    assert changes.policy([], "-   AWSManagedRulesCommonRuleSet")
    assert changes.policy([], "+      Protocol: HTTP")
    assert changes.policy([], "+      Protocol: HTTPS") == []


def test_apply_needs_approval_and_audit_is_complete():
    led = changes.Ledger()
    ps = props("dns_stale")
    led.register(ps)
    a = ps[0].id
    with pytest.raises(PermissionError):
        led.apply(a)
    with pytest.raises(ValueError):
        led.approve(a, "assistant")
    led.approve(a, "sam")
    assert led.apply(a).state == "applied (simulated)" and led.actions[a].record["control"] == "CC8.1"
    assert [e["event"] for e in led.audit if e["action"] == a] == ["proposed", "approved", "applied"]


def test_blocked_action_cannot_be_approved():
    led = changes.Ledger()
    ps = props("vpn_mtu")
    led.register(ps)
    with pytest.raises(PermissionError):
        led.approve(ps[1].id, "sam")
