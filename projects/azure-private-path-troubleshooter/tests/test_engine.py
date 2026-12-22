import re
from pathlib import Path

import pytest

from privpath import changes
from privpath.engine import nsg_verdict
from privpath.estate import rule
from privpath.gate import main

BLOCKED_AT = {"INC-4182": "DNS", "INC-4190": "Source NSG", "INC-4203": "Destination NSG", "INC-4217": "Route"}


@pytest.mark.parametrize("ticket,hop", BLOCKED_AT.items())
def test_each_ticket_is_blocked_at_its_own_hop(ticket, hop):
    result = changes.diagnose(ticket)
    assert not result["reachable"]
    assert [h["hop"] for h in result["hops"] if not h["ok"]] == [hop]


@pytest.mark.parametrize("ticket", BLOCKED_AT)
def test_private_fix_passes_and_quick_fix_is_refused_though_it_may_connect(ticket):
    assert changes.review(ticket, "private")["approved"]
    assert not changes.review(ticket, "quick")["approved"]


def test_lowest_priority_number_wins():
    rules = [rule("deny", 300, "Inbound", "Deny", "*", "*", "*"), rule("allow", 100, "Inbound", "Allow", "*", "*", 443)]
    assert nsg_verdict(rules, "Inbound", "10.1.0.4", "10.2.0.4", 443)[:2] == (True, "allow")
    assert nsg_verdict(rules, "Inbound", "10.1.0.4", "10.2.0.4", 22)[:2] == (False, "deny")


def test_default_rules_refuse_internet_inbound():
    assert nsg_verdict([], "Inbound", "198.51.100.7", "10.2.0.4", 443)[:2] == (False, "DenyAllInBound")


def test_gate_exit_code_follows_the_verdict():
    assert main(["INC-4182", "private"]) == 0
    assert main(["INC-4182", "quick"]) == 1


def test_proposed_terraform_refers_only_to_declared_resources():
    base = (Path(__file__).parent.parent / "terraform" / "main.tf").read_text()
    declared = set(re.findall(r'resource "(\w+)" "(\w+)"', base))
    for ticket in changes.TICKETS.values():
        for kind, name in re.findall(r"(azurerm_\w+)\.(\w+)\.(?:name|id)", ticket["fixes"]["private"]["terraform"]):
            assert (kind, name) in declared
