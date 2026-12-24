from ipaddress import IPv4Address, IPv4Network

import pytest

from backuppath import parse_asa, parse_huawei, parse_junos
from backuppath.model import InputError
from backuppath.network import detect


def test_huawei_trunk_lines_add_up_and_undo_takes_away():
    d = parse_huawei.parse("x", "x.cfg", "interface 10GE1/0/1\n port link-type trunk\n undo port trunk allow-pass vlan 1\n"
                           " port trunk allow-pass vlan 10 20 to 22\n port trunk allow-pass vlan 30\n")  # fmt: skip
    assert [v for v in range(1, 4095) if d.ifaces["10GE1/0/1"].carries(v)] == [10, 20, 21, 22, 30]
    assert not d.unread


def test_huawei_wildcards_and_rule_order():
    d = parse_huawei.parse("x", "x.cfg", "acl number 3001\n rule 5 permit tcp source 10.1.0.0 0.0.255.255 destination-port eq 443\n"
                           " rule 10 deny ip\n")  # fmt: skip
    first, last = d.acls["3001"].rules
    a, b = IPv4Address("10.1.9.9"), IPv4Address("8.8.8.8")
    assert first.matches(a, b, "tcp", 443) and not first.matches(a, b, "tcp", 80) and last.matches(b, a, "udp", 53)


def test_lines_that_are_not_understood_are_kept_not_dropped():
    d = parse_huawei.parse("x", "x.cfg", "interface Vlanif5\n ip address 10.0.0.1 24\n traffic-policy PBR inbound\n")
    assert d.unread == [(3, "traffic-policy PBR inbound")]
    j = parse_junos.parse("x", "x.conf", "set protocols isis interface ae0.0\nset system host-name r1\n")
    assert j.unread == [(1, "set protocols isis interface ae0.0")]
    a = parse_asa.parse("x", "x.cfg", "hostname f\nrouter ospf 1\n network 10.0.0.0 255.0.0.0 area 0\n")
    assert a.unread == [(2, "router ospf 1")]


CURLY = """
system { host-name r1; }
interfaces {
    xe-0/0/0 {
        mtu 9192;
        unit 0 { family inet { address 10.0.0.1/30; } }
    }
    inactive: xe-0/0/1 { unit 0 { family inet { address 10.0.0.5/30; } } }
}
policy-options {
    prefix-list PUBLIC { 198.51.100.0/24; 203.0.113.0/24; }
}
"""


def test_junos_braces_and_set_form_give_the_same_device():
    d = parse_junos.parse("x", "x.conf", CURLY)
    assert d.name == "r1"
    assert str(d.ifaces["xe-0/0/0.0"].ip) == "10.0.0.1/30"
    assert d.ifaces["xe-0/0/0.0"].ip_mtu == 9178  # the Ethernet header is part of the Junos number
    assert "xe-0/0/1.0" not in d.ifaces
    assert [p for p, _ in d.prefix_lists["PUBLIC"]] == [IPv4Network("198.51.100.0/24"), IPv4Network("203.0.113.0/24")]


def test_junos_deactivate_hides_the_whole_branch():
    d = parse_junos.parse("x", "x", "set protocols bgp group A type external\nset protocols bgp group A peer-as 1\n"
                          "deactivate protocols bgp group A\n")  # fmt: skip
    assert not d.bgp


def test_asa_nat_order_and_named_ports():
    d = parse_asa.parse("x", "x.cfg", "interface Gi0/0\n nameif outside\n security-level 0\nobject network W\n host 10.0.0.5\n"
                        "object network N\n subnet 10.0.0.0 255.255.255.0\nobject network N\n nat (inside,outside) dynamic interface\n"
                        "object network W\n nat (inside,outside) static 198.51.100.9\n"
                        "access-list A extended permit tcp any object W eq https\n")  # fmt: skip
    assert [n.kind for n in d.nats] == ["static", "dynamic"]
    assert d.acls["A"].rules[0].dport == [(443, 443)]


@pytest.mark.parametrize(
    ("parser", "text", "say"),
    [
        (parse_huawei.parse, "interface Vlanif1\n ip address 10.0.0.999 24\n", "f line 2"),
        (parse_huawei.parse, "vlan batch 5000\n", "f line 1"),
        (parse_junos.parse, "set interfaces xe-0/0/0 unit 0 family inet address nonsense\n", "f line 1"),
        (parse_junos.parse, "interfaces {\n xe-0/0/0 {\n", "never closed"),
        (parse_asa.parse, "access-list A extended permit ip object NOPE any\n", "NOPE"),
        (parse_asa.parse, "route outside 0.0.0.0\n", "f line 1"),
    ],
)
def test_bad_lines_name_the_file_and_line(parser, text, say):
    with pytest.raises(InputError, match=say):
        parser("x", "f", text)


def test_vendor_is_recognised(files):
    assert {n: detect(t) for n, t in files.items() if not n.endswith(".yaml")} == {
        "edge-a1.conf": "junos", "edge-a2.conf": "junos", "fw-a.cfg": "asa", "fw-office.cfg": "asa",
        "ce-a1.cfg": "huawei", "ce-a2.cfg": "huawei", "ce-b1.cfg": "huawei", "acc-a1.cfg": "huawei",
    }  # fmt: skip
