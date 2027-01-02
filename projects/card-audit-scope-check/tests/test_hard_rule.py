"""The hard rule: which systems the card audit has to cover. Each trap in both halves."""

import json
import pathlib

import pytest
from tools import add_flow, add_rule, add_text, assignment, drop_flows, drop_rule, drop_texts, nsg, system

from cardscope.changes import run
from cardscope.engine import evaluate
from cardscope.records import load

ANSWERS = json.loads((pathlib.Path(__file__).parents[1] / "src/cardscope/data/main/answers.json").read_text())["systems"]
FAKE = "9999 9912 3456 789"


def card():
    body = "999999" + "123456789"
    total = sum((int(d) * 2 - 9 if int(d) > 4 else int(d) * 2) if i % 2 == 0 else int(d) for i, d in enumerate(reversed(body)))
    return body + str((10 - total % 10) % 10)


def group(files, name):
    return evaluate(files).group[name]


def test_every_system_of_the_main_firm(firm):
    got = evaluate(firm).group
    assert {k: v for k, v in got.items() if v != ANSWERS[k]["group"]} == {}


def test_only_denied_lines_are_no_connection_and_one_open_line_is(firm):
    assert group(firm, "installer-api") == 3
    add_flow(firm, "installer-api", "orders-db", 1433, "B")
    assert group(firm, "installer-api") == 2


def test_no_line_but_an_allowing_rule_still_counts(firm):
    assert group(firm, "data-sync") == 2
    drop_rule(firm, "nsg-data", "AllowNightlyJobs")
    assert group(firm, "data-sync") == 3


def test_a_rule_with_a_better_number_forbids_it(firm):
    assert group(firm, "sales-crm") == 3
    drop_rule(firm, "nsg-data", "DenyContactRecords")
    assert group(firm, "sales-crm") == 2


def test_subnet_and_network_card_must_both_allow(firm):
    add_rule(firm, "nsg-mail", 101, "Allow", "training-site", "mail-archive", 443)
    assert group(firm, "training-site") == 3
    add_rule(firm, "nsg-nic-mail-archive", 101, "Allow", "training-site", "mail-archive", 443)
    assert group(firm, "training-site") == 2


def test_priority_order_on_the_network_card_too(firm):
    add_rule(firm, "nsg-mail", 101, "Allow", "training-site", "mail-archive", 443)
    add_rule(firm, "nsg-nic-mail-archive", 101, "Allow", "training-site", "mail-archive", 443)
    add_rule(firm, "nsg-nic-mail-archive", 99, "Deny", "training-site", "mail-archive")
    assert group(firm, "training-site") == 3


def test_same_subnet_without_any_traffic(firm):
    assert group(firm, "orders-cache") == 1
    system(firm, "orders-cache")["subnet"] = "snet-web"
    system(firm, "orders-cache")["privateIPAddress"] = "10.2.20.200"
    assert group(firm, "orders-cache") == 3


def test_jump_server_passes_access_on(firm):
    assert group(firm, "admin-laptops") == 2
    assert group(firm, "scheduling") == 3
    for name in ("pay-api", "pay-db", "orders-db"):
        drop_flows(firm, "jump-server", name)
    drop_rule(firm, "nsg-payments", "AllowRemoteFromJumpServer")
    drop_rule(firm, "nsg-data", "AllowRemoteFromJumpServer")
    assert group(firm, "admin-laptops") == 3


def test_shared_monitoring_passes_nothing_on_and_the_control_is_named(firm):
    result = evaluate(firm)
    assert result.group["monitor"] == 2 and result.group["installer-portal"] == 3
    assert "monitor" in result.reason["installer-portal"]["control"].lower()
    add_flow(firm, "monitor", "pay-api", 3389)
    add_rule(firm, "nsg-payments", 125, "Allow", "monitor", "pay-api", 3389)
    add_rule(firm, "nsg-monitor", 101, "Allow", "installer-portal", "monitor", 3389)
    add_flow(firm, "installer-portal", "monitor", 3389)
    assert group(firm, "installer-portal") == 2


def test_pipeline_with_rights_and_no_traffic(firm):
    assert group(firm, "devops") == 2
    firm["service_connections.json"]["serviceConnections"][0]["authorizedPipelines"] = []
    assert group(firm, "devops") == 3


def test_rights_inherited_from_above(firm):
    assert group(firm, "automation") == 2
    assignment(firm, "grp-platform-automation")["scope"] = "/subscriptions/sub-main/resourceGroups/rg-installer"
    assert group(firm, "automation") == 3


def test_a_right_taken_away_last_week(firm):
    assert group(firm, "hr-system") == 3
    assignment(firm, "mi-hr-system")["endDateTime"] = None
    assert group(firm, "hr-system") == 2


def test_a_right_to_read_only_changes_nothing(firm):
    assert group(firm, "wiki") == 3
    assignment(firm, "mi-wiki")["roleDefinitionName"] = "Contributor"
    assert group(firm, "wiki") == 2


def test_test_copy_made_from_live_data(firm):
    assert group(firm, "test-db") == 1
    drop_texts(firm, "test-db")
    assert group(firm, "test-db") == 2


def test_a_serial_that_passes_the_check_digit_goes_to_a_person(firm):
    result = evaluate(firm)
    assert result.group["photo-store"] == 3
    assert any(p["system"] == "photo-store" for p in result.person)
    add_text(firm, "photo-store", "card " + card())
    assert group(firm, "photo-store") == 1


@pytest.mark.parametrize("text", ["card 4242424242424242", "card ****1234 on file", "card XXXX-XXXX-XXXX-1234", "card " + FAKE + "0"])
def test_test_card_and_masked_number_bring_nothing_in(firm, text):
    drop_texts(firm, "store-files")
    add_text(firm, "store-files", text)
    assert group(firm, "store-files") != 1
    add_text(firm, "store-files", "card " + card())
    assert group(firm, "store-files") == 1


def test_a_system_in_the_log_and_in_no_list(firm):
    result = evaluate(firm)
    assert [u["address"] for u in result.unlisted] == ["10.2.9.23"]
    assert len(result.group) == 48
    assert any("10.2.9.23" in p["what"] for p in result.person)
    drop_flows(firm, "10.2.9.23")
    assert evaluate(firm).unlisted == []


def test_a_switched_off_system(firm):
    assert group(firm, "old-pay-server") == 3
    system(firm, "old-pay-server")["powerState"] = "running"
    assert group(firm, "old-pay-server") == 1


def test_group_order_a_system_takes_the_highest_group(firm):
    result = evaluate(firm)
    assert result.group["pay-api"] == 1  # it also connects to card systems
    assert result.group["orders-db"] == 1


def test_every_reason_points_to_a_record_that_is_there(firm):
    result = evaluate(firm)
    for name, g in result.group.items():
        if g == 3:
            assert result.reason[name]["looked_at"], name
            continue
        proof = result.reason[name]["proof"]
        value = firm[proof["file"]]
        for step in proof["path"]:
            value = value[step]
        assert value == proof["value"], name


def test_the_four_choices():
    files = load("main")
    today = run(files, "today")
    firewall = run(files, "firewall")
    paylink = run(files, "paylink")
    clear = run(files, "paylink_clear")
    in_today = {n for n, g in today.after.group.items() if g < 3}
    assert today.left == []
    assert firewall.left == ["recon-share"]
    assert any("report database" in w.lower() for w in firewall.ways_back)
    assert paylink.left == ["softphone-admin", "wallboard"]
    assert not [n for n in paylink.left if today.after.holds.get(n)]
    assert {"orders-db", "report-db", "test-db", "mail-archive", "store-files", "dev-laptops"} <= set(clear.left)
    assert 0.35 <= len(clear.left) / len(in_today) <= 0.6
    assert "backup-vault" not in clear.left
    assert clear.backup_out == "2027-03-19"
    for choice in (today, firewall, paylink, clear):
        assert len(choice.work_order) == 4


def test_done_without_proof_moves_nothing(firm):
    planned = run(firm, "paylink_clear")
    assert planned.proof(firm)["met"] is False
    assert evaluate(firm).group["test-db"] == 1
    for entry in firm["text_export.json"]["entries"]:
        entry["done"] = True
    assert planned.proof(firm)["met"] is False
    assert evaluate(firm).group["test-db"] == 1
    firm["text_export.json"]["entries"] = []
    firm["inventory.json"]["backupItems"][0]["lastRecoveryPointWithNumbers"] = "2026-01-01"
    assert planned.proof(firm)["met"] is True
    assert evaluate(firm).group["test-db"] == 2


def test_the_same_press_gives_the_same_answer():
    a = run(load("main"), "paylink_clear")
    b = run(load("main"), "paylink_clear")
    assert a.after.group == b.after.group and a.after.reason == b.after.reason and a.work_order == b.work_order


def test_rules_are_read_in_priority_order(firm):
    rules = nsg(firm, "nsg-data")
    rules.reverse()
    assert group(firm, "sales-crm") == 3
