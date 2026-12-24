from datetime import date

import pytest

from switchoff import readers
from switchoff.finder import find, quote, span
from switchoff.judge import Case, judge
from switchoff.main import AFTER, SAMPLE
from switchoff.names import Server, collect
from switchoff.plan import write
from switchoff.readers import Unreadable

OLD, NEW = Server("DC01", "corp.example", "10.20.0.10"), Server("DC03", "corp.example", "10.20.0.12")
FILES = SAMPLE["files"]
MONDAY, FRIDAY = date(2027, 1, 11), date(2027, 1, 15)


def case(**change) -> Case:
    return Case(**({"old": OLD, "new": NEW, "files": FILES, "start": MONDAY, "off": FRIDAY} | change))


def items(**change) -> dict:
    return {i.finding.key: i for i in judge(case(**change)).items}


def marks(on: date = MONDAY) -> dict[str, date]:
    return {k: on for k, i in items().items() if i.finding.level != "cleanup" and not i.finding.follows}


def test_a_changed_setting_still_holds_the_server_until_the_last_lease_ends():
    v = judge(case(marks=marks()))
    assert v.answer == "no"
    assert v.earliest == date(2027, 1, 19)
    assert [i.finding.key for i in v.items if i.blocks] == ["dhcp:server:6"]
    assert v.held_by == "dhcp:server:6"


def test_on_the_day_the_last_lease_ends_the_answer_is_yes_and_the_day_before_it_is_no():
    assert judge(case(marks=marks(), off=date(2027, 1, 19))).answer == "yes"
    assert judge(case(marks=marks(), off=date(2027, 1, 18))).answer == "no"


def test_only_the_lease_of_scopes_that_inherit_the_server_option_counts():
    dhcp = FILES["dhcp"].replace("<LeaseDuration>1.00:00:00", "<LeaseDuration>30.00:00:00")
    # Phones has its own option 6, so its 30 days belong to that option and not to the server option.
    found = items(files=FILES | {"dhcp": dhcp})
    assert found["dhcp:server:6"].finding.wait == 8 * 86400
    assert found["dhcp:scope 10.20.30.0:6"].finding.wait == 30 * 86400


def test_a_later_file_that_still_says_the_old_server_beats_the_mark():
    later = {"later": AFTER["later"], "later_on": date(2027, 1, 13)}
    v = judge(case(marks=marks(), **later))
    denied = {i.finding.key for i in v.items if i.state == "denied"}
    assert denied == {"dhcp:scope 10.20.30.0:6", "gpo:Printers - Front Office:Printers:Reception"}
    assert "still says 10.20.0.10" in next(i.why for i in v.items if i.finding.key.startswith("dhcp:scope"))


def test_a_clean_later_file_starts_the_wait_and_does_not_end_it():
    v = items(later=AFTER["later"], later_on=date(2027, 1, 13))["dhcp:server:6"]
    assert (v.state, v.ready) == ("waiting", date(2027, 1, 21))


def test_a_mark_made_after_the_later_file_is_believed():
    later = {"later": AFTER["later"], "later_on": date(2027, 1, 13)}
    v = items(marks=marks() | {"dhcp:scope 10.20.30.0:6": date(2027, 1, 14)}, **later)["dhcp:scope 10.20.30.0:6"]
    assert (v.state, v.ready) == ("clear", FRIDAY)


def test_a_new_use_in_the_later_file_is_shown():
    later = {"devices": AFTER["later"]["devices"] + "Camera,10.20.1.99,10.20.0.10,,,\n"}
    v = items(later=later, later_on=FRIDAY)["device:Camera:dns"]
    assert v.new_in_later and v.blocks


def test_taking_over_the_address_keeps_address_users_and_not_name_users():
    v = judge(case(marks={}, takes_address=True))
    kept = {i.finding.key for i in v.items if i.state == "kept"}
    assert {"dhcp:server:6", "radius:10.20.1.23", "gpo:Printers - Front Office:Printers:Reception"} <= kept
    left = {i.finding.key for i in v.items if i.blocks and i.finding.source != "roles"}
    update = "gpo:Updates - Workstations:Registry:Set the intranet update service"
    assert left == {"gpo:Drives - All Staff:Drive Maps:P:", update, "zone:files.corp.example:CNAME", "fsmo:pdc"}
    assert v.earliest == date(2027, 1, 12)


def test_an_alias_of_an_alias_needs_one_change_at_its_root():
    found = items()
    root = "zone:files.corp.example:CNAME"
    follow = {k for k, i in found.items() if i.finding.follows == root}
    assert follow == {"zone:scans.corp.example:CNAME", "gpo:Drives - All Staff:Drive Maps:S:", "device:Copier-1:notes"}
    assert not any(found[k].blocks for k in follow)


def test_a_name_with_a_second_address_is_not_an_alias_of_the_old_server():
    names = collect(OLD, readers.zone(FILES["zone"], OLD.domain))
    assert set(names.aliases) == {"files.corp.example", "scans.corp.example", "intranet.corp.example"}


def test_a_loop_of_aliases_ends():
    names = collect(OLD, readers.zone("a CNAME b\nb CNAME a\nc CNAME dc01\n", OLD.domain))
    assert set(names.aliases) == {"c.corp.example"}


@pytest.mark.parametrize("text, how", [
    ("10.20.0.10", ["address"]), ("10.20.0.100", []), ("110.20.0.10", []), ("10.20.0.10:53", ["address"]),
    ("\\\\DC01\\x", ["name"]), ("dc010", []), ("old-dc01", []), ("dc01.other.example", []),
    ("LDAP://dc01.corp.example/ou", ["name"]), ("\\\\files\\x", ["alias"]), ("all files", []), ("files", ["alias"]),
])
def test_a_use_is_a_whole_name_or_address(text, how):
    names = collect(OLD, readers.zone(FILES["zone"], OLD.domain))
    assert [u.how for u in names.uses(text)] == how


def test_the_backup_server_with_a_near_address_is_not_a_finding():
    assert not any("nas" in k for k in items() if k.startswith("firewall"))


def test_a_sign_in_client_that_no_list_has_is_found():
    assert "no other file says" in items()["radius:10.20.1.23"].finding.breaks


def test_a_search_for_the_name_misses_most_uses():
    uses = [i.finding.how for i in items().values() if i.finding.how != "role"]
    assert (len(uses), uses.count("name"), uses.count("address"), uses.count("alias")) == (29, 10, 16, 3)


def test_an_unlinked_policy_never_blocks():
    v = items()["gpo:Old logon script:Scripts:Command"]
    assert v.finding.level == "cleanup" and not v.blocks


def test_a_missing_file_is_never_a_yes():
    files = {k: v for k, v in FILES.items() if k != "zone"}
    v = judge(case(files=files, marks={k: MONDAY for k in find(files, OLD, NEW).findings}, off=date(2027, 3, 1)))
    assert v.answer == "unsure" and v.gaps == ["DNS zone: not given."]


def test_a_server_that_no_file_mentions_is_never_a_yes():
    quiet = {"dhcp": "<DHCPServer><IPv4/></DHCPServer>", "gpo": "<GPOS><GPO><Name>x</Name></GPO></GPOS>",
             "zone": "x A 10.1.1.1", "firewall": "config a\nset b c\nend", "devices": "name,ip\n",
             "roles": "[X] DHCP Server      DHCP    Installed", "fsmo": FILES["fsmo"].replace("dc01", "dc02"),
             "nps": "<Root><Clients/></Root>"}
    v = judge(case(files=quiet | {"roles": "[X] GPMC      GPMC    Installed"}))
    assert v.answer == "unsure" and "No file mentions DC01" in v.gaps[0]


def test_a_wrong_old_address_is_pointed_out():
    wrong = Server("DC01", "corp.example", "10.20.0.99")
    assert find(FILES, wrong, NEW).warnings == ["The DNS zone says dc01.corp.example is 10.20.0.10, not 10.20.0.99."]


def test_a_failed_later_file_is_a_gap_and_does_not_clear_anything():
    v = judge(case(later={"dhcp": "<DHCPServer>"}, later_on=FRIDAY, marks=marks()))
    assert "dhcp" in v.errors and any("DHCP" in g for g in v.gaps)
    assert next(i for i in v.items if i.finding.key == "dhcp:server:6").state == "waiting"


def test_secrets_never_leave_the_readers():
    v = judge(case(later=AFTER["later"], later_on=FRIDAY))
    assert "invented-secret" not in repr(v) + write(case(), v)


@pytest.mark.parametrize("bad", [
    '<!DOCTYPE a [<!ENTITY x "y">]><DHCPServer/>', "<DHCPServer>", "hello", "", "<DHCPServer/>",
    "<DHCPServer><IPv4><Scopes><Scope><LeaseDuration>long</LeaseDuration></Scope></Scopes></IPv4></DHCPServer>",
])
def test_a_wrong_dhcp_file_is_refused_with_a_reason(bad):
    with pytest.raises(Unreadable):
        readers.dhcp(bad)


@pytest.mark.parametrize("source", list(readers.READERS))
@pytest.mark.parametrize("bad", ["", "\0\0", "just words", "<a/>", '"open', "((((", "[X]"])
def test_no_reader_fails_in_any_other_way(source, bad):
    try:
        readers.READERS[source](*([bad, "corp.example"] if source == "zone" else [bad]))
    except Unreadable:
        pass


def test_the_zone_reader_knows_what_real_zone_files_do():
    text = ('$ORIGIN corp.example.\n$TTL 1h\n@ IN SOA a. b. (1 2 3 4 ; note\n 5)\n'
            'web [AGE:3600] 1200 A 10.0.0.1 ; note\n    A 10.0.0.2\nt TXT "a ; b ( c"\n'
            '$ORIGIN sub.corp.example.\nx 1d IN CNAME web.corp.example.\n')
    got = [(r.owner, r.type, r.value, r.ttl) for r in readers.zone(text, "corp.example") if r.type != "SOA"]
    assert got == [("web.corp.example", "A", "10.0.0.1", 1200), ("web.corp.example", "A", "10.0.0.2", 3600),
                   ("x.sub.corp.example", "CNAME", "web.corp.example", 86400)]


@pytest.mark.parametrize("text, seconds", [("8.00:00:00", 691200), ("02:00:00", 7200), ("00:30:00", 1800)])
def test_lease_times(text, seconds):
    assert readers.lease_seconds(text) == seconds


def test_a_name_from_a_file_cannot_end_a_powershell_string():
    assert quote("a'; Remove-Item x; '") == "'a''; Remove-Item x; '''"
    assert quote("a\u2019; x\n y") == "'a\u2019\u2019; x  y'"


def test_the_plan_puts_the_longest_wait_first_and_every_step_has_a_way_back():
    plan = write(case(), judge(case()))
    at = [plan.index(x) for x in ("1. Give each service", "Server options, DNS servers", "3. Change devices by hand",
                                  "4. Move the operation masters", "## Switch-off")]
    assert at == sorted(at)
    assert "Set-DhcpServerv4OptionValue -ComputerName 'DC03' -DnsServer '10.20.0.12'" in plan
    assert plan.count("Go back:") >= 18


def test_a_policy_name_cannot_break_out_of_the_plan():
    gpo = FILES["gpo"].replace("Drives - All Staff", "x\n# Yes ` &lt;script&gt; [a](b)")
    files = FILES | {"gpo": gpo}
    plan = write(case(files=files), judge(case(files=files)))
    outside_code = [line for line in plan.splitlines() if not line.startswith("    ")]
    assert not any(line.startswith("# Yes") or "<script>" in line.replace("\\<", "") for line in outside_code)


@pytest.mark.parametrize("seconds, words", [(86400, "1 day"), (691200, "8 days"), (600, "10 minutes"), (90, "90 seconds")])
def test_span(seconds, words):
    assert span(seconds) == words


def test_a_lease_that_never_ends_needs_a_visit_and_not_a_wait():
    dhcp = FILES["dhcp"].replace("8.00:00:00", "10675199.02:48:05.4775807")
    f = items(files=FILES | {"dhcp": dhcp})["dhcp:server:6"].finding
    assert f.by_hand and f.wait == 0 and "never ends" in f.breaks and "ipconfig /renew" in f.change


@pytest.mark.parametrize("ttl", ["99999999999", "9" * 5000])
def test_an_absurd_ttl_is_no_crash(ttl):
    files = FILES | {"zone": FILES["zone"].replace("86400 A", f"{ttl} A")}
    assert judge(case(files=files)).answer == "no"


def test_an_unreadable_later_file_leaves_open_uses_open():
    broken = judge(case(later={"dhcp": "<x"}, later_on=date(2027, 1, 13)))
    assert {i.finding.key for i in broken.items if i.blocks} == {k for k, i in items().items() if i.blocks}
    assert "dhcp" in broken.errors


def test_the_new_server_has_to_be_a_dns_server_and_a_domain_controller():
    lines = [x for x in FILES["zone"].splitlines() if not ("NS\t" in x or "SRV" in x) or "dc03" not in x]
    without = FILES | {"zone": "\n".join(lines)}
    found = items(files=without)
    assert {"zone:new:NS", "zone:new:SRV"} <= {k for k, i in found.items() if i.blocks}
    assert not any(k.startswith("zone:new") for k in items())
    c = case(files=without)
    plan = write(c, judge(c))
    assert plan.index("Install-ADDSDomainController") < plan.index("Set-DhcpServerv4OptionValue")


def test_firewall_commands_are_complete_enough_to_paste():
    f = items()["radius:10.20.0.1"].finding
    assert f.change == 'config user radius\nedit "staff-vpn"\nset server 10.20.0.12\nend'
    nested = "config system x\nedit 1\nconfig servers\nedit 2\nset ip 10.20.0.10\nnext\nend\nnext\nend"
    f = items(files=FILES | {"firewall": nested})["firewall:system x / 1 / servers / 2:ip"].finding
    assert f.change == 'config system x\nedit "1"\nconfig servers\nedit "2"\nset ip 10.20.0.12\nend\nend'


def test_dhcp_commands_name_the_server_that_holds_the_role_by_then():
    assert "-ComputerName 'DC03'" in items()["dhcp:server:6"].finding.change


def test_the_address_of_a_sign_in_client_is_not_an_old_value():
    c = case()
    plan = write(c, judge(c))
    assert "From `10.20.1.23`" not in plan and "From `DHCP`" not in plan


def test_the_plan_gives_no_first_day_that_holds_while_a_file_is_missing():
    c = case(files={k: v for k, v in FILES.items() if k != "dhcp"})
    plan = write(c, judge(c))
    assert "First day that holds" not in plan and "A missing file can move it." in plan


def test_the_plan_says_when_a_change_came_too_late():
    c = case()
    assert "had to be done by Thu 7 Jan, before the work starts" in write(c, judge(c))
