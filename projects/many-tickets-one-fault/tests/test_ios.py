"""How Cisco IOS itself treats these lines. Each case is a rule an engineer has been bitten by."""
import pytest

from faultdesk import ios

UPLINK = """hostname SW
vlan 20,30
interface GigabitEthernet1/0/1
 switchport trunk allowed vlan 30,40
 switchport trunk allowed vlan add 99
 switchport mode trunk
interface Gi1/0/2
 switchport access vlan 20
interface Vlan40
 ip address 10.0.40.1 255.255.255.0
 ip access-group IN in
ip access-list extended IN
 10 permit tcp any any established
 25 deny ip any 10.0.10.0 0.0.0.255
 30 permit tcp any host 10.0.10.11 eq 445
"""


@pytest.fixture
def sw():
    return ios.read_config("SW", list(enumerate(UPLINK.splitlines(), 1)), "sw.log")


def change(sw, text):
    return [r for r in ios.apply(sw, text) if r["level"] != "ok"]


def test_a_long_vlan_list_continues_with_add(sw):
    assert sw.interfaces["Gi1/0/1"].allowed == {30, 40, 99}


@pytest.mark.parametrize("line, left", [
    ("switchport trunk allowed vlan 20", {20}),
    ("switchport trunk allowed vlan add 20", {20, 30, 40, 99}),
    ("switchport trunk allowed vlan remove 30-40", {99}),
    ("switchport trunk allowed vlan none", set()),
    ("sw tr al vl add 20,50-52", {20, 30, 40, 50, 51, 52, 99}),
])
def test_only_add_keeps_the_vlans_already_on_the_trunk(sw, line, left):
    assert change(sw, f"int gi1/0/1\n {line}") == []
    assert sw.interfaces["Gi1/0/1"].allowed == left


def test_all_and_except_and_no(sw):
    change(sw, "interface Gi1/0/1\nswitchport trunk allowed vlan except 20")
    allowed = sw.interfaces["Gi1/0/1"].allowed
    assert 20 not in allowed and {1, 19, 21, 4094} <= allowed
    change(sw, "interface Gi1/0/1\nno switchport trunk allowed vlan")
    assert len(sw.interfaces["Gi1/0/1"].allowed) == 4094


def test_acl_lines_sort_by_number_and_a_repeated_entry_changes_nothing(sw):
    notes = change(sw, "ip access-list extended IN\n 24 permit tcp any host 10.0.10.11 eq 445")
    assert "already" in notes[0]["message"] and [e.seq for e in sw.acls["IN"].entries] == [10, 25, 30]
    assert change(sw, "ip access-list ext IN\n no 30\n 24 permit tcp any host 10.0.10.11 eq 445") == []
    assert [e.seq for e in sw.acls["IN"].entries] == [10, 24, 25]


def test_acl_number_already_taken_is_an_error(sw):
    assert change(sw, "ip access-list extended IN\n 25 permit ip any any")[0]["level"] == "error"


def test_an_entry_without_a_number_goes_to_the_end(sw):
    change(sw, "ip access-list extended IN\n permit icmp any any")
    assert sw.acls["IN"].entries[-1].seq == 40


def test_err_disabled_needs_shutdown_then_no_shutdown(sw):
    port = sw.interfaces["Gi1/0/2"]
    port.status = "err-disabled"
    assert change(sw, "interface Gi1/0/2\n no shutdown")[0]["level"] == "warning"
    assert port.status == "err-disabled"
    change(sw, "interface Gi1/0/2\n shutdown\n no shutdown")
    assert port.up


@pytest.mark.parametrize("text", [
    "interface Gi9/9/9\n shutdown", "switchport access vlan 20", "interface Gi1/0/1\n switchport trunk allowed vlan 5000",
    "reload", "interface Gi1/0/1\n frobnicate", "interface Gi1/0/1\n switchport trunk allowed vlan add 30-20",
    "ip access-list extended IN\n 5 permit tcp any host 10.0.10.999 eq 445", "ip access-list extended IN\n 5 permit tcp any",
])
def test_a_line_that_is_not_understood_is_never_skipped_silently(sw, text):
    assert [r["level"] for r in change(sw, text)][-1] == "error"


def test_new_access_vlan_is_created_like_the_switch_does(sw):
    assert "creat" in change(sw, "interface Gi1/0/2\n switchport access vlan 77")[0]["message"].lower()
    assert 77 in sw.vlans


def test_interface_range(sw):
    change(sw, "interface range Gi1/0/1 - 2\n shutdown")
    assert not sw.interfaces["Gi1/0/1"].up and not sw.interfaces["Gi1/0/2"].up


def ace(text):
    return ios.parse_ace(text.split())


@pytest.mark.parametrize("text, packet, hit", [
    ("permit tcp any host 10.0.10.11 eq 445", ("tcp", "10.0.40.11", 50000, "10.0.10.11", 445, False), True),
    ("permit tcp any host 10.0.10.11 eq 445", ("tcp", "10.0.40.11", 50000, "10.0.10.12", 445, False), False),
    ("permit tcp any any established", ("tcp", "10.0.40.11", 9100, "10.0.10.12", 50000, True), True),
    ("permit tcp any any established", ("tcp", "10.0.40.11", 50000, "10.0.10.12", 445, False), False),
    ("deny ip any 10.0.0.0 0.0.255.255", ("udp", "10.0.40.11", 1, "10.0.77.3", 53, False), True),
    ("permit udp any any eq bootps", ("udp", "0.0.0.0", 68, "255.255.255.255", 67, False), True),
    ("permit tcp any any range 80 443", ("tcp", "10.0.40.11", 1, "10.0.77.3", 443, False), True),
    # An odd wildcard: every address whose last octet is even.
    ("permit ip 10.0.40.0 0.0.0.254 any", ("tcp", "10.0.40.12", 1, "10.0.77.3", 443, False), True),
    ("permit ip 10.0.40.0 0.0.0.254 any", ("tcp", "10.0.40.13", 1, "10.0.77.3", 443, False), False),
])
def test_ace_matching(text, packet, hit):
    assert ace(text).matches(ios.Packet.of(*packet)) is hit
