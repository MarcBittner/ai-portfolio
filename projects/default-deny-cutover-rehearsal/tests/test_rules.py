"""Rule languages against answers worked out by hand."""
import json

import pytest

from cutover import asa, cloud, estate
from cutover.net import InputError, Packet, ip
from cutover.sample import make_flows

BASE = """interface G0
 nameif inside
 security-level 100
 ip address 10.1.0.1 255.255.0.0
interface G1
 nameif outside
 security-level 0
 ip address 10.9.0.1 255.255.255.252
route outside 0.0.0.0 0.0.0.0 10.9.0.2
"""


def ask(acl: str, src="10.1.0.5", dst="10.2.0.5", proto="tcp", port=443, groups=(), day="2027-01-16", wave=0):
    fw = asa.read(BASE + acl + "\naccess-group A in interface inside\n", "f.cfg")
    p = Packet(ip(src), ip(dst), proto, port, frozenset(groups))
    return fw.decide(p, "inside", fw.interfaces["outside"], day, wave)


def test_first_matching_line_wins_and_the_end_drops():
    acl = "access-list A extended deny tcp any host 10.2.0.5 eq 443\naccess-list A extended permit tcp any any"
    assert ask(acl)[0] is False and ask(acl)[1].line == 10
    assert ask(acl, port=80)[0] is True
    ok, rule, note = ask(acl, proto="udp")
    assert (ok, rule) == (False, None) and "nothing matched" in note


def test_a_login_group_rule_needs_the_login():
    acl = r"access-list A extended permit tcp user-group CORP\\care any host 10.2.0.5 eq https log"
    assert ask(acl)[0] is False
    assert ask(acl, groups=[r"CORP\care"])[0] is True


def test_objects_ranges_and_named_ports():
    acl = """object network DB
 host 10.2.0.5
object-group network ALL-DB
 network-object object DB
 network-object 10.3.0.0 255.255.255.0
object-group service WEB tcp
 port-object eq https
 port-object range 8000 8010
access-list A extended permit tcp any object-group ALL-DB object-group WEB"""
    assert [ask(acl, port=p)[0] for p in (443, 8000, 8010, 8011)] == [True, True, True, False]
    assert ask(acl, dst="10.3.0.255")[0] and not ask(acl, dst="10.3.1.0")[0]


def test_a_time_range_ends_after_its_last_day():
    acl = "time-range T\n absolute end 23:59 15 February 2027\naccess-list A extended permit ip any any log time-range T"
    assert ask(acl, day="2027-02-15")[0] is True
    assert ask(acl, day="2027-02-16")[0] is False


def test_a_wave_removes_only_the_line_under_its_remark():
    acl = "access-list A remark cutover wave 2\naccess-list A extended permit tcp any any\naccess-list A extended permit tcp any any eq 443"
    assert ask(acl, port=22, wave=1)[0] is True
    assert ask(acl, port=22, wave=2)[0] is False
    assert ask(acl, port=443, wave=2)[1].line == 12


def test_without_an_access_list_the_security_level_decides():
    fw = asa.read(BASE, "f.cfg")
    p = Packet(1, 2, "tcp", 1)
    assert fw.decide(p, "inside", fw.interfaces["outside"], "2027-01-01", 0)[0] is True
    assert fw.decide(p, "outside", fw.interfaces["inside"], "2027-01-01", 0)[0] is False


@pytest.mark.parametrize(("line", "why"), [
    ("access-list A extended permit tcp any any eq 70000", "line 10"),
    ("access-list A extended permit tcp 10.0.0.1 255.0.0.0 any", "not a network"),
    ("access-list A extended permit tcp object NOPE any", "not defined"),
    ("access-list A extended permit gre any any", "protocol"),
    ("access-list A extended allow ip any any", "permit or deny"),
    ("access-list A extended permit tcp any any established", "not read"),
    ("access-list A extended permit tcp any", "cannot read"),
    ("access-list A extended permit ip any any time-range X", "time-range"),
])
def test_a_line_that_cannot_be_read_stops_with_its_number(line, why):
    with pytest.raises(InputError, match="f.cfg line 10") as e:
        ask(line)
    assert why in str(e.value)


def nsg(*rules):
    fields = ("name", "priority", "access", "protocol", "sourceAddressPrefix", "destinationPortRange", "description")
    return cloud.read(json.dumps({
        "virtualNetwork": {"addressPrefixes": ["10.40.0.0/16"], "connectedPrefixes": ["10.20.0.0/16"], "attachment": "10.9.0.2",
                           "gateway": "10.9.0.1"},
        "networkSecurityGroups": [{"name": "n", "subnets": ["10.40.8.0/24"], "securityRules": [
            dict(zip(fields, r, strict=True)) | {"destinationAddressPrefix": "*"} for r in rules]}]}), "azure.json")


def test_azure_lets_the_whole_connected_network_in_when_nobody_denies_it():
    p = Packet(ip("10.20.0.9"), ip("10.40.8.15"), "tcp", 3389)
    ok, rule, _ = nsg().decide(p, "2027-01-01", 0)
    assert ok and rule.line == 65000
    ok, rule, _ = nsg(("stop", 4000, "Deny", "*", "*", "*", "")).decide(p, "2027-01-01", 0)
    assert not ok and rule.line == 4000
    assert nsg().decide(p.moved(src=ip("8.8.8.8")), "2027-01-01", 0)[1].line == 65500


def test_azure_lower_number_wins_whatever_the_order_in_the_file():
    p = Packet(ip("10.20.0.9"), ip("10.40.8.15"), "tcp", 443)
    n = nsg(("deny", 300, "Deny", "*", "*", "*", ""), ("web", 200, "Allow", "Tcp", "10.20.0.0/16", "443", ""))
    assert n.decide(p, "2027-01-01", 0)[1].line == 200
    with pytest.raises(InputError, match="both have priority 300"):
        nsg(("a", 300, "Deny", "*", "*", "*", ""), ("b", 300, "Deny", "*", "*", "*", ""))


def test_aws_allows_when_one_group_allows_and_follows_a_group_reference():
    c = cloud.read(json.dumps({
        "Vpc": {"CidrBlock": "10.50.0.0/16", "Attachment": "10.9.0.2", "Gateway": "10.9.0.1"},
        "Instances": [{"Name": "web", "PrivateIpAddress": "10.50.0.1", "SecurityGroups": ["web"]},
                      {"Name": "db", "PrivateIpAddress": "10.50.0.2", "SecurityGroups": ["db"]}],
        "SecurityGroups": [{"GroupId": "web", "IpPermissions": []},
                           {"GroupId": "db", "IpPermissions": [{"IpProtocol": "tcp", "FromPort": 5432, "ToPort": 5432,
                                                                "UserIdGroupPairs": [{"GroupId": "web"}]}]}]}), "aws.json")
    p = Packet(ip("10.50.0.1"), ip("10.50.0.2"), "tcp", 5432)
    assert c.decide(p, "2027-01-01", 0)[0] is True
    assert c.decide(p.moved(src=ip("10.50.0.3")), "2027-01-01", 0)[0] is False
    assert "no instance" in c.decide(p.moved(dst=ip("10.50.0.9")), "2027-01-01", 0)[2]


def test_the_acquired_office_is_translated_before_the_data_center_sees_it(files):
    e = estate.load(files)
    p = e.packet(ip("10.40.17.22"), ip("10.30.10.10"), "tcp", 443, r"ACQ\care-team")
    t = e.trace(p, "fw-acquired/office", "2027-01-23", 2)
    assert t.result == "permit"
    assert t.hops[0].moved == "10.40.17.22 becomes 100.64.17.22"
    assert t.hops[1].src == ip("100.64.17.22")


def test_traffic_to_the_acquired_office_uses_the_translated_address(files):
    e = estate.load(files)
    fw = e.devices["fw-acquired"]
    assert fw.translate_in(Packet(1, ip("100.64.200.12"), "tcp", 22), "uplink").dst == ip("10.40.200.12")


def test_the_log_is_the_one_the_generator_writes(files):
    assert files["flows.csv"] == make_flows.lines()


def test_two_interfaces_of_one_level_need_the_same_security_command():
    base = BASE.replace("security-level 0", "security-level 100") + "access-list A permit ip any any\naccess-group A in interface inside\n"
    p = Packet(ip("10.1.0.5"), ip("10.2.0.5"), "tcp", 443)
    for extra, ok in (("", False), ("same-security-traffic permit inter-interface\n", True)):
        fw = asa.read(base + extra, "f.cfg")
        assert fw.decide(p, "inside", fw.interfaces["outside"], "2027-01-01", 0)[0] is ok
