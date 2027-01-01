"""The sample, worked out by hand, and the cases that would make the tool lie."""

import json
import re

import pytest

from movecheck.check import analyse
from movecheck.errors import InputError
from movecheck.fixes import apply
from movecheck.sample import FILES


def files(**change):
    return dict(FILES) | change


def sheet(old, new, base=None):
    text = base or FILES["sheet"]
    assert old in text
    return files(sheet=text.replace(old, new))


def ids(result, level="stop"):
    return [f.id for f in result.findings if f.level == level]


def find(result, prefix):
    return next(f for f in result.findings if f.id.startswith(prefix))


def test_the_sample_move_is_stopped_for_four_reasons():
    result = analyse(FILES)
    assert ids(result) == ["blocked:10.20.6.17:445", "wrong:rates.corp.example", "destroys:azurerm_public_ip.egress",
                           "clock"]
    assert ids(result, "hand") == ["smoke", "unread"]
    assert result.verdict == "no-go"
    # Ledger export and the wrong rating server; the address and the clock are seen before.
    assert result.late == 2


def test_nine_connections_and_the_wiki_knows_four():
    result = analyse(FILES)
    assert len(result.connections) == 9
    assert sum(c.documented for c in result.connections) == 4


def test_the_month_end_export_fails_after_the_old_server_is_off():
    finding = find(analyse(FILES), "blocked")
    assert finding.late
    assert "Sun 31 Jan 2027, 02:00" in finding.found_out
    assert "8 days after the old server is switched off" in finding.found_out
    assert {e.file for e in finding.evidence} == {"scripts", "tasks"}


def test_a_port_check_passes_on_the_wrong_machine_but_an_address_check_does_not():
    finding = find(analyse(FILES), "wrong")
    assert finding.late and "passes" in finding.found_out
    fixed = analyse(sheet("rates.corp.example:443", "rates.corp.example:443@10.20.4.33"))
    assert not find(fixed, "wrong").late


def test_a_smoke_check_moves_the_discovery_before_the_decision():
    result = analyse(sheet("  - api.sign.example:443\n\nwindow", "  - files02.corp.example:445\n\nwindow"))
    assert not find(result, "blocked").late


def test_the_four_fixes_open_the_way_and_the_smoke_checks_fill_the_gap():
    now = dict(FILES)
    for expected in (3, 2, 1, 0):
        result = analyse(now)
        now, _ = apply(now, result.findings[0].id)
        assert len(ids(analyse(now))) == expected
    now, _ = apply(now, "smoke")
    result = analyse(now)
    assert (result.verdict, ids(result, "hand")) == ("by-hand", ["unread"])
    now["scripts"] += "\n=== C:\\Jobs\\purge.vbs\n' deletes D:\\Scans older than ten years\n"
    assert analyse(now).verdict == "go"


def test_fixes_keep_the_comments_of_the_sheet():
    now, change = apply(FILES, "clock")
    assert "dns_ttl_seconds: 300" in now["sheet"]
    assert now["sheet"].count("#") == FILES["sheet"].count("#")
    assert "Sat 16 Jan 2027, 21:00" in change.text


def test_the_new_rule_sits_before_the_one_that_blocks():
    now, change = apply(FILES, "blocked:10.20.6.17:445")
    rules = [r["change"]["after"] for r in json.loads(now["plan"])["resource_changes"] if "rule" in r["type"]]
    new = next(r for r in rules if r["name"] == "allow-out-10-20-6-17-445")
    assert new["priority"] == 3999
    assert new["destination_address_prefix"] == "10.20.6.17"
    assert 'resource "azurerm_network_security_rule"' in change.text


def test_a_group_with_inline_rules_gets_an_inline_rule():
    plan = json.loads(FILES["plan"])
    changes = plan["resource_changes"]
    rules = [c["change"]["after"] for c in changes if c["type"] == "azurerm_network_security_rule"]
    plan["resource_changes"] = [c for c in changes if c["type"] != "azurerm_network_security_rule"]
    group = next(c for c in plan["resource_changes"] if c["type"] == "azurerm_network_security_group")
    group["change"]["after"]["security_rule"] = rules
    now, change = apply(files(plan=json.dumps(plan)), "blocked:10.20.6.17:445")
    assert change.text.lstrip("# \n").split("security_rule {")[0].count("resource ") == 0
    assert "security_rule {" in change.text
    assert "blocked:10.20.6.17:445" not in ids(analyse(now))


def test_a_name_only_the_old_hosts_file_knows():
    result = analyse(sheet("  rates.corp.example: 10.20.4.30\n", ""))
    assert "noname:rates.corp.example" in ids(result)
    now, _ = apply(sheet("  rates.corp.example: 10.20.4.30\n", ""), "noname:rates.corp.example")
    assert "noname:rates.corp.example" not in ids(analyse(now))


def test_a_name_nobody_can_resolve_is_not_called_fine():
    result = analyse(sheet("  letters.corp.example: 10.20.4.44\n", ""))
    assert "unknown:letters.corp.example" in ids(result, "hand")


def test_config_that_points_at_the_old_server_breaks_when_it_is_switched_off():
    config = FILES["webconfig"].replace("http://letters.corp.example:8090", "http://10.20.4.10:8090")
    finding = find(analyse(files(webconfig=config)), "old:")
    assert finding.level == "stop" and finding.late
    assert "Sat 23 Jan 2027, 18:00" in finding.found_out


def test_a_private_network_the_new_server_cannot_reach():
    result = analyse(sheet("files02.corp.example: 10.20.6.17", "files02.corp.example: 172.16.9.9"))
    assert "noroute:172.16.9.9" in ids(result)


def test_blocked_callers_are_found():
    plan = FILES["plan"].replace('"10.20.4.60"', '"10.20.4.61"')
    finding = find(analyse(files(plan=plan)), "callers:8443")
    assert finding.level == "stop" and "10.20.4.60" in finding.why
    now, _ = apply(files(plan=plan), "callers:8443")
    assert not any("callers" in i for i in ids(analyse(now)))


def test_an_unreadable_rule_is_a_question_not_a_pass():
    plan = FILES["plan"].replace('"Internet"', '"AppService.WestEurope"')
    result = analyse(files(plan=plan))
    assert "undecided:203.0.113.40:443" in ids(result, "hand")


def test_a_step_without_undo_before_the_decision_stops_the_move():
    base = FILES["sheet"]
    cut = base.replace("    undo: Stop the app on the new server\n    undo_planned: 5\n    undo_rehearsed: 5\n", "")
    assert cut != base
    finding = find(analyse(files(sheet=cut)), "clock")
    assert "Start the app on the new server" in finding.why and finding.fix is None


def test_no_decision_step_stops_the_move():
    assert "nodecision" in ids(analyse(sheet("    decision: true\n", "")))


def test_lower_ttl_is_only_offered_when_it_helps():
    result = analyse(sheet("dns_ttl_seconds: 3600", "dns_ttl_seconds: 300")).findings
    assert "clock" not in [f.id for f in result]
    late = sheet("end: 2027-01-17 01:00", "end: 2027-01-17 00:30", base=FILES["sheet"].replace("3600", "300"))
    assert find(analyse(late), "clock").fix is None


@pytest.mark.parametrize("name, text", [
    ("sheet", ""), ("sheet", "a: [1"), ("sheet", "a: &x [1]\nb: *x"), ("sheet", "application: x"), ("sheet", "- 1"),
    ("plan", ""), ("plan", "{"), ("plan", "[]"), ("plan", '{"resource_changes": [1]}'), ("plan", "[" * 100000),
    ("sheet", "[" * 20000),
])
def test_unusable_files_are_named(name, text):
    with pytest.raises(InputError) as error:
        analyse(files(**{name: text}))
    assert error.value.file == name


def test_empty_files_are_questions():
    result = analyse(files(connections="", webconfig="", tasks="", scripts="", hosts=""))
    assert "empty" in ids(result, "hand")


def test_the_smoke_script_pins_private_addresses_only():
    script = analyse(FILES).smoke_script
    assert "Name = 'rates.corp.example'; Port = 443; Address = '10.20.4.33'" in script
    assert "Name = 'api.sign.example'; Port = 443; Address = ''" in script
    assert not re.search(r"[^\x00-\x7f]", script)


def test_passwords_do_not_come_back():
    config = FILES["webconfig"].replace("Integrated Security=SSPI", "User ID=sa;Password=hunter2")
    assert "hunter2" not in analyse(files(webconfig=config)).model_dump_json()


def test_each_button_says_what_it_changes():
    assert [f.fix.label for f in analyse(FILES).findings if f.fix] == [
        "Allow port 445 to 10.20.6.17 only", "Carry the hosts line over", "Write the real zones into the code",
        "Lower the DNS TTL to 300 seconds", "Add 5 checks to the smoke test"]


def test_an_old_server_that_is_off_before_the_decision_is_no_way_back():
    # The decision ends at 00:25 and the old server would be back at 01:30.
    for off in ("2027-01-10 18:00", "2027-01-17 00:25", "2027-01-17 01:29"):
        finding = find(analyse(sheet("switched_off: 2027-01-23 18:00", f"switched_off: {off}")), "offearly")
        assert finding.level == "stop" and "01:30" in finding.why
    assert "offearly" not in ids(analyse(sheet("switched_off: 2027-01-23 18:00", "switched_off: 2027-01-17 01:30")))


@pytest.mark.parametrize("start, end", [("9999-12-31 22:00", "9999-12-31 23:59"), ("0001-01-01 00:00", "2027-01-17 01:00"),
                                        ("tomorrow", "2027-01-17 01:00")])
def test_a_date_that_cannot_be_used_is_explained(start, end):
    text = FILES["sheet"].replace("2027-01-16 22:00", start).replace("2027-01-17 01:00", end)
    with pytest.raises(InputError) as error:
        analyse(files(sheet=text))
    assert "write it as 2027-01-16 22:00" in error.value.message and "%" not in error.value.message


def test_a_quote_in_a_name_cannot_end_the_text_in_the_smoke_script():
    config = FILES["webconfig"].replace('host="mail.corp.example"', 'host="mail\'x"')
    script = analyse(files(webconfig=config, hosts=FILES["hosts"] + "\n10.20.4.25 mail'x\n")).smoke_script
    assert "Name = 'mail''x'" in script
