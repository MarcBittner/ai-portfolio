import pytest

from conduitcheck import sample
from conduitcheck.analyze import lookup, violations
from conduitcheck.fortios import ChangeError, apply_change
from conduitcheck.review import review, rollback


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
    report = review(base(), sample.DRAFTS["requested"])
    assert report["verdict"] == "BLOCKED"
    v = report["violations"][0]
    assert (v["from_zone"], v["to_zone"]) == ("Enterprise IT", "Fueling cell")
    assert v["bypasses_dmz"] is True
    assert v["example"] == {"src": "10.10.50.23", "dst": "10.20.0.11", "proto": "tcp", "port": 502}
    assert "h-safety-plc" in v["reaches"]


def test_same_rule_below_the_deny_never_matches_and_the_ticket_is_not_met():
    report = review(base(), sample.DRAFTS["below_deny"])
    assert report["violations"] == []
    assert report["verdict"] == "INEFFECTIVE"
    assert report["need"]["met"] is False
    assert report["never_matches"] == [{"id": 8, "name": "INTEGRATOR-PLC-ACCESS", "hidden_by": [5]}]


def test_jump_host_fix_meets_the_ticket_and_keeps_required_flows():
    report = review(base(), sample.DRAFTS["jump_host"])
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
    change = sample.DRAFTS["jump_host"].replace('"HTTPS"', '"ALL"')
    report = review(base(), change)
    assert report["verdict"] == "BLOCKED"
    assert report["violations"][0]["bypasses_dmz"] is False


def test_breaking_a_required_flow_is_not_passed():
    report = review(base(), "config firewall policy\n delete 4\nend\n")
    assert report["verdict"] == "INEFFECTIVE"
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
        sample.DRAFTS["jump_host"]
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
