"""The sample, worked out by hand from terraform/*.tf before the code was written.

Office network 10.60.64.0/18 = 10.60.64.0 to 10.60.127.255. Contact center zone b is 10.60.64.0/20, inside it.
Zone a is 10.60.16.0/20, outside it. So replies to zone b turn into the office, replies to zone a do not.
"""

import copy

import pytest

from pathcheck.check import check
from pathcheck.plan import load_sample
from pathcheck.repair import hold_back, repair

PLAN, PATHS = load_sample()


@pytest.fixture(scope="module")
def result():
    return check(PLAN, PATHS)


def verdicts(r):
    return {p["id"]: p["verdict"] for p in r["paths"]}


def test_terraform_counts_match_the_plan(result):
    assert result["counts"] == {"create": 8, "update": 1, "delete": 0, "replace": 0}


def test_every_path_gets_the_answer_worked_out_by_hand(result):
    assert verdicts(result) == {
        "eligibility": "breaks",
        "screen": "breaks",
        "load": "works",
        "desktop-claims": "works",
        "desktop-intake": "works",
        "app-db": "works",
        "office-legacy": "works",
        "office-claims": "missing",
        "office-intake": "works",
        "office-db": "opens",
        "office-desktops": "shut",
        "contact-db": "shut",
    }


def path(r, pid):
    return next(p for p in r["paths"] if p["id"] == pid)


def test_lookup_arrives_and_only_the_reply_to_one_zone_is_lost(result):
    p = path(result, "eligibility")
    assert p["today"]["state"] == "open"
    assert p["after"]["state"] == "partly"
    assert p["after"]["failing"] == ["aws_subnet.contact_b"]
    t = p["after"]["trace"]
    assert t["request"]["arrived"] and not t["reply"]["arrived"]
    assert p["today"]["trace"]["source"] == t["source"], "both sides must show the same address"
    last = t["reply"]["hops"][-1]
    assert "vnet-acquired-office" in last["text"]


def test_lookup_needs_two_changes_held_back_one_in_each_cloud(result):
    causes = path(result, "eligibility")["causes"]
    assert "aws_ec2_transit_gateway_route.acquired" in causes
    assert "azurerm_virtual_network_peering.hub_to_acquired" in causes


def test_database_opens_although_a_deny_rule_is_planned(result):
    p = path(result, "office-db")
    text = " ".join(h["text"] for h in p["after"]["trace"]["request"]["hops"])
    assert "office-to-claims" in text
    assert "not applied to private endpoints" in text


def test_new_path_fails_on_the_name_not_on_the_route(result):
    hop = path(result, "office-claims")["after"]["trace"]["name"]["hops"][-1]
    assert "claims.internal" in hop["text"] and hop["ok"] is False


def test_overlap_is_named(result):
    assert any("vnet-acquired-office" in f["text"] and "vpc-contact-center" in f["text"] for f in result["findings"])


def test_an_old_rule_now_lets_the_office_servers_into_the_claims_app(result):
    row = next(u for u in result["unlisted"] if u["from"] == "azurerm_subnet.acquired_servers" and u["ports"] == [443])
    assert row["to"] == "azurerm_subnet.claims_app" and row["after"] == "open" and row["today"] == "closed"


def test_repair_makes_every_path_right_with_four_edits():
    fix = repair(PLAN, PATHS)
    assert fix["found"] and len(fix["edits"]) == 4
    after = check(PLAN, PATHS, fix["changes"])
    assert set(verdicts(after).values()) == {"works", "shut"}


def test_repair_still_holds_when_the_unlisted_path_is_written_down():
    extra = {"id": "servers-app", "name": "Office servers to the claims app", "from": ["azurerm_subnet.acquired_servers"], "to": "azurerm_subnet.claims_app", "port": 443, "want": "closed", "new": False}
    paths = [*PATHS, extra]
    first = repair(PLAN, PATHS)["changes"]
    assert verdicts(check(PLAN, paths, first))["servers-app"] == "opens"
    fix = repair(PLAN, paths, first)
    assert fix["found"]
    assert set(verdicts(check(PLAN, paths, fix["changes"])).values()) == {"works", "shut"}


def test_safe_part_keeps_every_path_of_today_and_drops_the_new_one():
    safe = hold_back(PLAN, PATHS)
    assert safe["found"]
    # The firewall rule has to go too: with the peering gone, replies reach contact center zone b again, and that
    # zone lies inside the range 10.60.64.0/18 the rule was written for.
    assert set(safe["held"]) == {
        "azurerm_firewall_policy_rule_collection_group.acquired",
        "azurerm_virtual_network_peering.hub_to_acquired",
        "azurerm_virtual_network_peering.acquired_to_hub",
        "aws_ec2_transit_gateway_route.acquired",
    }
    v = verdicts(check(PLAN, PATHS, safe["changes"]))
    assert [k for k, x in v.items() if x not in ("works", "shut")] == ["office-claims", "office-intake"]


@pytest.mark.parametrize("want", ["open", "closed"])
@pytest.mark.parametrize(
    ("start", "end"),
    [
        (["azurerm_subnet.typo"], "azurerm_subnet.desktops"),
        (["azurerm_subnet.desktops", "azurerm_subnet.typo"], "azurerm_subnet.claims_private"),
        (["azurerm_subnet.desktops"], "azurerm_subnet.typo"),
        (["azurerm_subnet.desktops"], "aws_vpc.contact"),
        (["azurerm_virtual_network.hub"], "azurerm_subnet.desktops"),
    ],
)
def test_a_name_that_is_not_in_the_plan_is_never_called_closed(start, end, want):
    row = check(PLAN, [{"from": start, "to": end, "port": 443, "want": want}])["paths"][0]
    assert row["verdict"] == "unsure"
    assert "plan" in row["after"]["text"] or "subnet" in row["after"]["text"]


def test_a_start_that_the_plan_removes_is_closed():
    held = {"azurerm_subnet.desktops": {"hold": True}}
    gone = copy.deepcopy(PLAN)
    del gone.after["azurerm_subnet.desktops"]
    p = [{"from": "azurerm_subnet.desktops", "to": "api.claims.internal", "port": 443, "want": "closed"}]
    assert check(gone, p)["paths"][0]["verdict"] == "shut"
    assert check(gone, p, held)["paths"][0]["verdict"] == "stays_open"
