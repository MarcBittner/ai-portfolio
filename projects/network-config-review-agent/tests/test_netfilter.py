import pytest

from netreview import netfilter as nf
from netreview.data import SCENARIOS, build


def cfg(name="clean-baseline"):
    return nf.parse(SCENARIOS[name].config)


def trace(c, src, dst, proto, port, iif="cni0"):
    return nf.simulate(c, src, dst, proto, port, iif)


def test_service_vip_is_translated_before_filtering():
    t = trace(cfg(), "10.244.1.7", "10.96.40.7", "tcp", 8080)
    assert t.delivered and t.dst_after == "10.244.1.20" and t.dport_after == 8080 and t.oif == "cni0"
    assert "DNAT" in [s.action for s in t.steps]


def test_ingress_nat_then_forward_accept_on_translated_port():
    t = trace(cfg(), "203.0.113.9", "10.0.1.5", "tcp", 443, "eth0")
    assert t.delivered and (t.dst_after, t.dport_after) == ("10.244.0.9", 8443)


def test_egress_is_masqueraded_and_needs_it():
    t = trace(cfg(), "10.244.1.7", "93.184.216.34", "tcp", 443)
    assert t.delivered and t.snat and t.need_snat and t.oif == "eth0"


def test_default_policy_drop_has_no_rule_line():
    t = trace(cfg("dns-egress"), "10.244.1.7", "10.96.0.10", "udp", 53)
    assert t.verdict == "DROP" and t.decided_line is None and "policy" in t.reason


def test_blackhole_route_is_longest_prefix_and_stops_before_filter():
    t = trace(cfg("stale-route"), "10.244.1.7", "10.96.40.7", "tcp", 8080)
    assert t.verdict == "BLACKHOLE" and cfg("stale-route").route_at(t.route_line).kind == "blackhole"
    assert not any(s.table == "filter" for s in t.steps)


def test_no_route():
    text = build().replace("default via 10.0.0.1 dev eth0\n", "")
    assert trace(nf.parse(text), "10.244.1.7", "8.8.8.8", "tcp", 443).verdict == "NO_ROUTE"


def test_established_rule_does_not_match_first_packet():
    t = trace(cfg(), "10.244.1.7", "10.244.2.50", "tcp", 5432)
    assert not t.delivered and cfg().rule_at(t.decided_line).chain == "TENANT-ISOLATION"


def test_negated_source_and_chain_return():
    text = build(late=["-A FORWARD ! -s 10.244.0.0/16 -d 10.244.3.0/24 -j ACCEPT"])
    c = nf.parse(text)
    assert trace(c, "198.51.100.1", "10.244.3.4", "tcp", 80, "eth0").delivered
    assert not trace(c, "10.244.1.7", "10.244.3.4", "tcp", 80).delivered


def test_shadowed_rules_found_only_when_the_accept_is_first():
    assert nf.shadowed(cfg()) == []
    pairs = nf.shadowed(cfg("tenant-shadow"))
    assert len(pairs) == 2 and {a.chain for a, _ in pairs} == {"TENANT-ISOLATION"}
    assert {b.comment for _, b in pairs} == {"temp: debug cross-namespace"}


@pytest.mark.parametrize("bad,msg", [
    ("### ip route\ndefault via 1.1.1.1 dev eth0\n", "node"),
    (build().replace("-j TENANT-ISOLATION", "-j NOPE"), "undeclared chain"),
    (build().replace("*nat", "*mangle"), "unsupported table"),
    (build().replace("-s 10.244.0.0/16 -o eth0", "-s 10.244.0.0/99 -o eth0"), "bad address"),
    ("junk", "before the first"),
])
def test_bad_config_is_rejected_with_a_message(bad, msg):
    with pytest.raises(nf.ConfigError, match=msg):
        nf.parse(bad)


def test_jump_loop_is_caught():
    text = build().replace(":TENANT-ISOLATION - [0:0]", ":TENANT-ISOLATION - [0:0]\n:LOOP - [0:0]").replace(
        "-A TENANT-ISOLATION -s 10.244.1.0/24 -d 10.244.2.0/24 -j DROP",
        "-A TENANT-ISOLATION -j LOOP\n-A LOOP -j TENANT-ISOLATION")
    with pytest.raises(nf.ConfigError, match="nest too deep"):
        trace(nf.parse(text), "10.244.1.7", "10.244.2.50", "tcp", 5432)
