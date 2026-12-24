import copy
import re

import pytest
from helpers import change, lab_input

from twotunnel import commands, plan, rules
from twotunnel.model import InputError
from twotunnel.tunnels import Lab

UP = {"outer": True, "inner": True}


def ids(p, order):
    return p["orders"][order]


def test_safe_order_never_drops_a_tunnel_and_ends_with_every_rule_met():
    s = lab_input()
    p = plan.build(s)
    assert p["manual"] == [] and p["left_out"] == []
    walk = plan.walk(s, ids(p, "safe"))
    assert len(walk["steps"]) == len(p["edits"]) and all(x["outcome"] == "ok" for x in walk["steps"])
    assert all(x["tunnels"] == UP for x in walk["steps"])
    done = Lab(walk["result"])
    assert [r["id"] for r in rules.check(done) if r["status"] != "pass"] == []
    assert done.cold("A")[0] == done.cold("B")[0] == UP


def test_safe_order_widens_before_it_narrows():
    order = ids(plan.build(lab_input()), "safe")
    at = order.index
    assert at("offer:outer:B") < at("strip:outer:A")
    assert at("trust:inner:A") < at("enroll:inner:B") < at("untrust:inner:A")
    # A timed revert or a crash reboots the far box, so the deadlock goes first.
    assert at("crl:outer:B") == 0


def test_box_by_box_from_the_far_end_locks_the_engineer_out():
    s = lab_input()
    walk = plan.walk(s, ids(plan.build(s), "far"))
    last = walk["steps"][-1]
    assert last["id"] == "enroll:inner:B" and last["outcome"] == "drop"
    assert last["tunnels"] == {"outer": True, "inner": False}
    assert last["travel"] is True and walk["not_reached"]
    # Standing at Harbor, the same mistake can be undone on the spot.
    s["seat"] = "B"
    assert plan.walk(s, ids(plan.build(lab_input()), "far"))["steps"][-1]["travel"] is False


def test_box_by_box_from_the_near_end_drops_both_but_can_be_undone_here():
    s = lab_input()
    last = plan.walk(s, ids(plan.build(s), "near"))["steps"][-1]
    assert last["id"] == "strip:outer:A" and last["tunnels"] == {"outer": False, "inner": False}
    assert last["travel"] is False


def _same(text):
    """Order counts inside an access list. Elsewhere two configs with the same lines are the same."""
    acl = [re.sub(r"^ \d+ ", " ", ln) for ln in text.splitlines() if re.match(r" (\d+ )?(permit|deny)", ln)]
    return acl, sorted(ln for ln in text.splitlines() if not re.match(r" (\d+ )?(permit|deny)", ln))


def replay_with_rollbacks(s):
    p = plan.build(s)
    by_id = {e["id"]: e for e in p["edits"]}
    for id_ in p["orders"]["safe"]:
        for c in by_id[id_]["changes"]:
            box = s["boxes"][c["box"]]
            after = commands.run(box["config"], c["commands"])
            assert after != box["config"], id_
            assert _same(commands.run(after, c["rollback"])) == _same(box["config"]), id_
            box["config"] = after
            box["pem"] += c["pem"]
    return p


def test_every_rollback_restores_the_config_it_started_from():
    replay_with_rollbacks(lab_input())


JUNOS_WEAK = """delete security ike proposal CNSA
set security ike proposal OLD authentication-method ecdsa-signatures-384
set security ike proposal OLD dh-group group14
set security ike proposal OLD authentication-algorithm sha-256
set security ike proposal OLD encryption-algorithm aes-256-cbc
delete security ike policy INNER proposals CNSA
set security ike policy INNER proposals OLD
set security ipsec proposal CNSA encryption-algorithm aes-256-cbc
set security ipsec proposal CNSA authentication-algorithm hmac-sha-256-128
set system services telnet"""


def test_weak_inner_gateways_are_repaired_without_a_drop():
    s = lab_input()
    for box in ("A-inner", "B-inner"):
        s = change(s, box, JUNOS_WEAK)
    p = replay_with_rollbacks(copy.deepcopy(s))
    walk = plan.walk(s, ids(p, "safe"))
    assert p["left_out"] == [] and p["manual"] == []
    assert walk["steps"][-1]["open"] == 0 and all(x["tunnels"] == UP for x in walk["steps"])


def test_value_that_cannot_overlap_is_changed_on_both_ends_together():
    s = lab_input()
    for box in ("A-outer", "B-outer"):
        s = change(s, box, "crypto ipsec profile OUTER\n set pfs group14")
    p = plan.build(s)
    pair = next(e for e in p["edits"] if e["id"] == "pfs:outer")
    assert [c["box"] for c in pair["changes"]] == ["B-outer", "A-outer"]  # far end first
    walk = plan.walk(s, ids(p, "safe"))
    assert all(x["outcome"] == "ok" for x in walk["steps"]) and pair["id"] in ids(p, "safe")


def test_certificate_from_a_ca_the_lab_does_not_hold_is_left_to_the_ca_operator(monkeypatch):
    monkeypatch.setattr("twotunnel.pki.lab_ca_key", lambda ca: None)
    p = plan.build(lab_input())
    assert any("harbor-inner" in m for m in p["manual"])
    assert "enroll:inner:B" not in ids(p, "safe") and "untrust:inner:A" not in ids(p, "safe")
    assert "untrust:inner:A" in [x["id"] for x in p["left_out"]]


def test_without_a_near_crl_server_the_plan_asks_for_one():
    s = lab_input()
    s["crl_servers"] = s["crl_servers"].replace("http://10.20.1.10/outer.crl\n", "")
    p = plan.build(s)
    assert any("CRL" in m and "Harbor" in m for m in p["manual"])
    assert not any(e["id"] == "crl:outer:B" for e in p["edits"])


def test_order_with_an_unknown_or_repeated_step_is_refused():
    for bad in (["nope"], ["strip:outer:A", "strip:outer:A"]):
        with pytest.raises(InputError):
            plan.walk(lab_input(), bad)


def test_four_cisco_gateways_with_a_wrong_ca_are_repaired_too():
    """The inner pair rebuilt from the outer configs, with the far one enrolled at the outer CA."""
    s = lab_input()
    for site, other, name, peer in (("A", "B", "ridge", "harbor"), ("B", "A", "harbor", "ridge")):
        net, far = ("10.10.1", "10.20.1") if site == "A" else ("10.20.1", "10.10.1")
        red, cdp = ("192.168.10", "192.168.10") if site == "A" else ("192.168.20", "192.168.20")
        cfg = commands.run(s["boxes"][f"{site}-outer"]["config"], "interface GigabitEthernet1\n no ip access-group")
        for old, new in ((f"{name}-outer", f"{name}-inner"), (f"{peer}-outer", f"{peer}-inner"),
                         (f"ip address {net}.1 ", f"ip address {red}.1 "),
                         ("tunnel destination 203.0.113.2" if site == "A" else "tunnel destination 198.51.100.2",
                          f"tunnel destination {far}.2"),
                         ("198.51.100.2 255.255.255.252" if site == "A" else "203.0.113.2 255.255.255.252",
                          f"{net}.2 255.255.255.0"),
                         ("198.51.100.1" if site == "A" else "203.0.113.1", f"{net}.1"),
                         (f"ip route {far}.0 255.255.255.0 Tunnel10", ""), ("ip mtu 1400", "ip mtu 1346")):
            assert old in cfg, old
            cfg = cfg.replace(old, new)
        own, peers = ("INNER-CA", "OUTER-CA") if site == "A" else ("OUTER-CA", "INNER-CA")
        cfg = commands.run(cfg, f"""crypto pki trustpoint INNER-CA
 revocation-check crl
crypto pki certificate map NEAR 5
 issuer-name co lab inner ca
crypto pki trustpoint INNER-CA
 match certificate NEAR override cdp url http://{cdp}.10/inner.crl
crypto ikev2 profile OUTER
 no pki trustpoint OUTER-CA
 pki trustpoint {own} sign
 pki trustpoint {peers} verify""")
        pem = s["boxes"][f"{site}-inner"]["pem"]
        s["boxes"][f"{site}-inner"] = {
            "config": cfg, "pem": pem.replace("local RIDGE-INNER", "local INNER-CA").replace("local HARBOR-INNER",
                                                                                            "local OUTER-CA")}
    assert Lab(s).running() == UP
    p = replay_with_rollbacks(copy.deepcopy(s))
    walk = plan.walk(s, ids(p, "safe"))
    assert p["left_out"] == [] and p["manual"] == []
    assert walk["steps"][-1]["open"] == 0 and all(x["tunnels"] == UP for x in walk["steps"])


def test_when_the_tunnel_is_already_down_only_near_steps_are_planned():
    s = change(lab_input(), "A-outer", "crypto ikev2 policy OUTER\n no proposal LEGACY")
    p = plan.build(s)
    assert p["orders"]["safe"] and all(i.endswith(":A") for i in p["orders"]["safe"])
    assert any("on site" in x["why"] for x in p["left_out"])
    first = plan.walk(s, ["offer:outer:B"])["steps"][0]
    assert first["outcome"] == "no way in" and first["travel"]
    s["seat"] = "B"  # Standing at Harbor, the same repair starts there and brings the tunnels back.
    walk = plan.walk(s, plan.build(s)["orders"]["safe"])
    assert walk["steps"][-1]["tunnels"] == UP and walk["steps"][-1]["open"] == 0


def test_expired_crl_is_sent_to_the_ca_operator():
    p = plan.build(lab_input(as_of="2026-03-20"))
    assert any("Publish a new CRL" in m for m in p["manual"])
