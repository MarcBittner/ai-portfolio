import pytest

from awstriage import agent, tools
from awstriage.evaluate import evidence_resolves
from awstriage.fixtures import KINDS, SOURCES, build

CHECK_FOR = {"sg_ingress": "check_security_group", "nacl_ephemeral": "check_nacl", "tls_expired": "check_tls", "vpn_mtu": "check_mtu",
             "dns_stale": "check_dns", "waf_partner": "check_waf"}


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("seed", range(10))
def test_exactly_the_injected_check_fires(kind, seed):
    inc = build(kind, seed)
    assert agent.all_supported(inc) == ([CHECK_FOR[kind]] if kind in CHECK_FOR else [])


@pytest.mark.parametrize("kind", KINDS)
def test_finding_matches_injection_and_evidence_resolves(kind):
    inc = build(kind, 3)
    a = agent.investigate(inc)
    f = a["findings"][0] if a["findings"] else None
    assert (f["cause"] if f else "healthy") == inc.truth["cause"]
    assert evidence_resolves(inc, f)
    if f:
        assert f["evidence"] and a["controls"]


def test_false_alarm_tests_everything_and_finds_nothing():
    a = agent.investigate(build("healthy", 0))
    assert a["findings"] == [] and a["verdict"]["fault_found"] is False
    assert a["verdict"]["tests_run"] == 6 and a["verdict"]["hypotheses_rejected"] == 6 and a["controls"] == []


def test_symptom_orders_hypotheses_and_stops_at_first_support():
    a = agent.investigate(build("vpn_mtu", 0))
    assert a["steps"][0]["tool"] == "check_mtu" and len(a["steps"]) == 1
    t = agent.investigate(build("tls_expired", 0))
    assert t["steps"][0]["tool"] == "check_tls"
    d = agent.investigate(build("sg_ingress", 0))
    assert [s["tool"] for s in d["steps"]] == ["check_dns", "check_security_group"]
    assert d["steps"][0]["result"] == "rejected" and d["steps"][1]["result"] == "supported"


def test_scanner_rejects_and_blocks_are_not_findings():
    inc = build("healthy", 1)
    assert "REJECT" in inc.sources["flow_logs"] and "BLOCK" in inc.sources["waf_log"]
    assert not tools.check_security_group(inc).supported and not tools.check_waf(inc).supported


def test_sg_check_needs_the_missing_rule_not_just_rejects():
    inc = build("sg_ingress", 0)
    port = tools.check_security_group(inc).facts["port"]
    inc.sources["template"] = inc.sources["template"].replace(
        "FromPort: 5439, ToPort: 5439, SourceSecurityGroupId: !Ref ReportingSecurityGroup",
        f"FromPort: {port}, ToPort: {port}, SourceSecurityGroupId: !Ref AppSecurityGroup")
    assert not tools.check_security_group(inc).supported


def test_mtu_numbers_are_computed_from_the_capture():
    r = tools.check_mtu(build("vpn_mtu", 4))
    assert r.facts["mss_clamp"] == r.facts["mtu"] - 40 and r.facts["segment"] == 1448 and r.facts["retransmits"] >= 6


def test_tls_days_expired_uses_the_incident_clock():
    r = tools.check_tls(build("tls_expired", 0))
    assert r.facts["days_expired"] >= 1 and r.facts["failed_handshakes"] >= 8


def test_waf_ignores_blocks_outside_partner_range():
    inc = build("waf_partner", 0)
    f = tools.check_waf(inc)
    assert f.facts["ip"].startswith("198.51.100.") and f.facts["blocks"] >= 8


def test_every_source_exists_for_every_kind():
    for k in KINDS:
        assert all(build(k, 0).sources[s] for s in SOURCES)
