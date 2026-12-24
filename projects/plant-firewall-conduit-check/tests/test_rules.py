import ipaddress
import random
import time

import pytest

from conduitcheck import sample
from conduitcheck.analyze import lookup, violations, zone_of
from conduitcheck.fortios import PING, ChangeError, apply_change
from conduitcheck.review import review, rollback

DRAFTS = sample.drafts(sample.baseline())


def base():
    return sample.baseline()


def policy(body, move=""):
    return f"config firewall policy\n edit 0\n{body}\n next\n{move}end\n"


def rule(src_if, dst_if, src, dst, service, action="accept"):
    return (
        f' set srcintf "{src_if}"\n set dstintf "{dst_if}"\n set srcaddr "{src}"\n'
        f' set dstaddr "{dst}"\n set service "{service}"\n set action {action}'
    )


def test_running_config_is_clean():
    assert violations(base()) == []
    report = review(base(), "")
    assert all(f["ok"] for f in report["flows"])


def test_direct_it_to_cell_rule_is_blocked_with_a_concrete_packet():
    report = review(base(), DRAFTS["requested"])
    assert report["verdict"] == "BLOCKED"
    v = report["violations"][0]
    assert (v["from_zone"], v["to_zone"]) == ("Enterprise IT", "Fueling cell")
    assert v["bypasses_dmz"] is True
    assert v["example"] == {"src": "10.10.50.23", "dst": "10.20.0.11", "proto": "tcp", "port": 502}
    assert "h-safety-plc" in v["reaches"]


def test_same_rule_below_the_deny_never_matches_and_the_ticket_is_not_met():
    report = review(base(), DRAFTS["below_deny"])
    assert report["violations"] == []
    assert report["verdict"] == "NOT READY"
    assert report["need"]["met"] is False
    assert report["never_matches"] == [{"id": 8, "name": "INTEGRATOR-PLC-ACCESS", "hidden_by": [5]}]


def test_jump_host_fix_meets_the_ticket_and_keeps_required_flows():
    report = review(base(), DRAFTS["jump_host"])
    assert report["verdict"] == "PASS"
    assert report["need"] == {"met": True, "via": "through the jump host"}
    assert all(f["ok"] for f in report["flows"])


def test_first_match_wins_so_a_deny_above_removes_only_what_it_covers():
    change = policy(
        rule("corp", "ot-cell", "h-integrator-laptop", "grp-fueling-skid", "ALL"), " move 8 before 5\n"
    ) + policy(rule("corp", "ot-cell", "all", "all", "MODBUS", "deny"), " move 9 before 8\n")
    v = violations(apply_change(base(), change))
    assert v and v[0]["example"]["port"] != 502


def test_widening_an_address_group_is_caught_even_without_a_new_policy():
    change = 'config firewall addrgrp\n edit "grp-jump-users"\n  set member "grp-jump-users" "all"\n next\nend\n'
    with pytest.raises(ChangeError, match="contains itself"):
        apply_change(base(), change)
    change = 'config firewall addrgrp\n edit "grp-ews"\n  set member "h-ews" "h-historian"\n next\nend\n'
    report = review(base(), change)
    assert report["verdict"] == "BLOCKED"
    assert {v["policy_id"] for v in report["violations"]} == {2, 3}


def test_more_services_than_the_conduit_allows_is_a_violation():
    change = DRAFTS["jump_host"].replace('"HTTPS"', '"ALL"')
    report = review(base(), change)
    assert report["verdict"] == "BLOCKED"
    assert report["violations"][0]["bypasses_dmz"] is False


def test_breaking_a_required_flow_is_not_passed():
    report = review(base(), "config firewall policy\n delete 4\nend\n")
    assert report["verdict"] == "NOT READY"
    assert [f["name"] for f in report["flows"] if not f["ok"]] == ["Historian replication to the DMZ replica"]


@pytest.mark.parametrize(
    "change, message",
    [
        (policy(rule("corp", "ot-cell", "nope", "all", "ALL")), "unknown address"),
        (policy(rule("corp", "ot-cell", "all", "all", "ALL") + "\n set srcaddr-negate enable"), "srcaddr-negate"),
        (policy(rule("corp", "ot-cell", "all", "all", "ALL") + '\n set groups "vendors"'), "groups"),
        ("config router static\nend\n", "not supported"),
        ("config firewall policy\n edit 0\n", "never closed"),
        ("config firewall policy\n move 77 before 5\nend\n", "no policy 77"),
    ],
)
def test_what_the_checker_cannot_model_is_refused(change, message):
    with pytest.raises(ChangeError, match=message):
        apply_change(base(), change)


def test_policy_lookup_names_the_matching_policy():
    hit = lookup(base(), "10.10.50.23", "10.20.0.11", "tcp", 502)
    assert (hit["action"], hit["policy_id"]) == ("deny", 5)
    assert lookup(base(), "10.10.50.23", "10.30.0.20", "udp", 9)["policy_id"] == 5
    assert lookup(base(), "10.20.0.11", "10.10.50.23", "tcp", 80) == {
        "action": "deny", "policy_id": 0, "policy_name": "implicit deny"
    }


def test_rollback_script_restores_the_running_config():
    change = (
        DRAFTS["jump_host"]
        + 'config firewall addrgrp\n edit "grp-ews"\n  set member "h-ews" "h-jump"\n next\nend\n'
        + "config firewall policy\n delete 4\n move 7 before 1\nend\n"
    )
    after = apply_change(base(), change)
    assert after != base()
    assert apply_change(after, rollback(base(), after)) == base()


def test_deeply_shared_groups_resolve_quickly():
    groups = "".join(f' edit "g{i}"\n  set member "g{i + 1}" "g{i + 2}"\n next\n' for i in range(60))
    text = f'config firewall addrgrp\n{groups} edit "g60"\n  set member "all"\n next\n edit "g61"\n  set member "all"\n next\nend\n'
    assert apply_change(base(), text).resolve_address("g0")


def test_editing_one_protocol_of_a_service_keeps_the_other_as_the_firewall_does():
    change = 'config firewall service custom\n edit "ENIP"\n  set tcp-portrange 44818 80\n next\nend\n'
    after = apply_change(base(), change)
    assert lookup(after, "10.30.0.20", "10.20.0.11", "udp", 2222)["action"] == "accept"
    assert lookup(after, "10.30.0.20", "10.20.0.11", "tcp", 80)["action"] == "accept"


def test_rollback_removes_a_protocol_a_name_and_an_icmp_setting_that_were_added():
    change = (
        'config firewall service custom\n edit "MODBUS"\n  set udp-portrange 502\n next\n'
        ' edit "HIST-REPL"\n  unset tcp-portrange\n  set protocol ICMP\n next\nend\n'
    )
    after = apply_change(base(), change)
    script = rollback(base(), after)
    assert "unset udp-portrange" in script
    assert apply_change(after, script) == base()
    unnamed = apply_change(base(), "config firewall policy\n edit 1\n  unset name\n next\nend\n")
    assert "unset name" in rollback(unnamed, base())
    assert apply_change(base(), rollback(unnamed, base())) == unnamed


def test_a_deny_for_ping_does_not_hide_the_rest_of_icmp():
    change = (
        'config firewall service custom\n edit "ANY-ICMP"\n  set protocol ICMP\n next\nend\n'
        + policy(rule("corp", "ot-cell", "all", "all", "PING", "deny"), " move 8 before 5\n")
        + policy(rule("corp", "ot-cell", "all", "all", "ANY-ICMP"), " move 9 before 5\n")
    )
    report = review(base(), change)
    assert report["verdict"] == "BLOCKED"
    assert lookup(apply_change(base(), change), "10.10.50.23", "10.20.0.11", "icmp", 0)["policy_id"] == 8


def test_an_address_outside_the_plant_is_never_passed_and_is_named():
    change = DRAFTS["jump_host"] + (
        'config firewall address\n edit "h-new-plc"\n  set subnet 10.99.0.5 255.255.255.255\n next\nend\n'
        + policy(rule("corp", "ot-cell", "h-integrator-laptop", "h-new-plc", "MODBUS"), " move 9 before 5\n")
    )
    report = review(base(), change)
    assert report["verdict"] == "NOT READY"
    assert report["unplaced"] == [{"id": 9, "name": "", "address": "h-new-plc", "interfaces": ["ot-cell"]}]


def test_a_change_that_changes_nothing_says_so():
    assert review(base(), "")["verdict"] == "NO CHANGE"
    assert review(base(), "config firewall policy\n move 5 before 6\nend\n")["verdict"] == "NO CHANGE"


def test_the_safety_plc_is_in_no_conduit():
    for src in ("10.10.50.23", "10.35.0.10", "10.30.0.20", "172.31.10.50"):
        assert lookup(base(), src, "10.20.0.40", "tcp", 502)["action"] == "deny"
    change = 'config firewall addrgrp\n edit "grp-skid-control"\n  set member "grp-fueling-skid"\n next\nend\n'
    assert review(base(), change)["violations"][0]["reaches"] == ["h-safety-plc"]


@pytest.mark.parametrize(
    "change, message",
    [
        ("config firewall policy\n edit ²\n", "edited by its number"),
        ("config firewall policy\n delete ²\nend\n", "no policy"),
        ("config firewall policy\n delete " + "9" * 5000 + "\nend\n", "no policy"),
        ("config \ud800", "cannot be read"),
        ("config firewall policy\n edit 0\n  set name \"ENG-TO-JUMP\"\n"
         + rule("corp", "idmz", "all", "h-jump", "HTTPS") + "\n next\nend\n", "already used by policy 1"),
    ],
)
def test_odd_input_is_refused_in_words(change, message):
    with pytest.raises(ChangeError, match=message) as refused:
        apply_change(base(), change)
    assert len(str(refused.value)) < 200


def test_a_change_built_to_be_slow_is_refused_quickly():
    ports = " ".join(str(1 + i * 17) for i in range(90))
    change = f"config firewall service custom\n edit s\n  set tcp-portrange {ports}\n next\nend\n" + "".join(
        "config firewall policy\n edit 0\n  set srcintf any\n  set dstintf any\n  set srcaddr h-jump h-ews h-historian\n"
        "  set dstaddr h-jump h-ews h-plc-fill h-skid-hmi\n  set service s\n  set action accept\n next\nend\n"
        for _ in range(12)
    )
    start = time.perf_counter()
    with pytest.raises(ChangeError, match="too intricate"):
        review(base(), change)
    assert time.perf_counter() - start < 2


def test_the_block_arithmetic_agrees_with_looking_up_single_packets():
    """Random configs: a packet is in a reported excess exactly when it is accepted outside each conduit."""
    dice = random.Random(17)
    hosts = [sample.ip(a) for a in sample.HOSTS.values()] + [sample.ip("10.20.0.99"), sample.ip("10.10.9.9")]
    names = [*sample.HOSTS, *["all"] * 8, *["grp-fueling-skid"] * 3]
    seen = {True: 0, False: 0}
    for _ in range(60):
        change = ""
        for n in range(4):
            change += policy(
                rule(dice.choice(["any", "any", "corp", "idmz"]), dice.choice(["any", "any", "ot-cell", "ot-ops"]),
                     dice.choice(names), dice.choice(names), dice.choice(["ALL", "HTTPS", "RDP", "MODBUS", "PING"]),
                     dice.choice(["accept", "accept", "deny"])))
            change += f"config firewall policy\n move {8 + n} before {dice.choice([1, 5])}\nend\n"
        config = apply_change(base(), change)
        found = violations(config)
        for _ in range(150):
            a, b = dice.sample(hosts, 2)
            number = dice.choice([22, 443, 502, 3389, 5450, 65536 + 2222, PING])
            source, target = zone_of(a), zone_of(b)
            if source == target:
                continue
            proto = ("tcp", "udp", "icmp")[number // 65536]
            hit = lookup(config, *(str(ipaddress.IPv4Address(x)) for x in (a, b)), proto, number % 65536)
            allowed = any(
                (c[1], c[2]) == (source, target)
                and all(any(lo <= x <= hi for lo, hi in part) for x, part in zip((a, b, number), c[3:6]))
                for c in sample.CONDUITS
            )
            outside = hit["action"] == "accept" and not allowed
            reported = any(
                v["policy_id"] == hit["policy_id"] and v["pair"] == [source, target]
                and any(all(lo <= x <= hi for x, (lo, hi) in zip((a, b, number), box)) for box in v["boxes"])
                for v in found
            )
            assert outside == reported
            seen[outside] += 1
    assert min(seen.values()) > 200
