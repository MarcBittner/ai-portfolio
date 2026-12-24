"""Guides as people really paste them: full command output, and commands the model does not know."""
import pytest
from test_walk import AUTHOR, LAN, READER, SSH, bash, expect, guide, states

from guiderun.walk import analyse, walk

UP = ("ip addr add 10.30.0.1/24 dev <lan>", "ip link set <lan> up")
INPUT = "nft add chain inet filter input '{ type filter hook input priority 0 ; policy accept ; }'"
DROP = "nft add chain inet filter input '{ policy drop ; }'"


@pytest.mark.parametrize("commands, shown", [
    (("ping -c 3 203.0.113.80",),
     ("PING 203.0.113.80 (203.0.113.80) 56(84) bytes of data.", "64 bytes from 203.0.113.80: icmp_seq=1 ttl=63 time=0.4 ms", "",
      "3 packets transmitted, 3 received, 0% packet loss, time 2003ms")),
    ((*UP, "ip addr show dev <lan>"),
     ("3: <lan>: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000",
      "    link/ether 52:54:00:12:34:56 brd ff:ff:ff:ff:ff:ff", "    inet 10.30.0.1/24 scope global <lan>")),
    ((*UP, "ip -br addr"), ("lo  UNKNOWN  127.0.0.1/8 ::1/128", "<lan>  UP  10.30.0.1/24 fe80::5054:ff:fe12:3456/64")),
    (("ip route show",), ("default via 198.51.100.1 dev ens3 proto static onlink",)),
    (("curl http://203.0.113.80/",), ("<html>ok</html>",)),
])
def test_output_copied_from_a_real_terminal_is_no_stop(commands, shown):
    assert states(guide(bash(*commands) + expect(*shown), before=LAN), READER) == ["ok"]


@pytest.mark.parametrize("commands, shown", [
    (("ip addr add 10.30.0.1/24 dev <lan>", "ip addr show dev <lan>"), "3: <lan>: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 state UP group default"),
    ((*UP, "ip -br addr show dev <lan>"), "<lan>  UP  10.30.0.9/24"),
    (("ip route show",), "default via 198.51.100.7 dev ens3 proto static"),
    (("ping -c 3 203.0.113.80",), "3 packets transmitted, 0 received, 100% packet loss, time 2003ms"),
    (("sysctl net.ipv4.ip_forward",), "net.ipv4.ip_forward = 1"),
])
def test_output_that_differs_in_what_counts_is_still_a_stop(commands, shown):
    assert walk(guide(bash(*commands) + expect(shown), before=LAN), READER)["finding"]["kind"] == "output"


def test_output_the_model_cannot_know_is_not_judged():
    r = walk(guide(bash("uname -r") + expect("6.1.0-18-amd64")), READER)
    assert r["finding"] is None and r["steps"][0]["state"] == "not judged"


def test_a_page_shown_after_curl_does_not_excuse_a_failed_curl():
    r = walk(guide(bash("curl http://10.30.0.10/") + expect("<html>ok</html>")), READER)
    assert r["steps"][0]["state"] == "stuck"


def test_a_device_made_by_an_unknown_command_is_not_called_missing():
    for make, name in (("ip link add br0 type bridge", "br0"), ("ip link add link ens4 name ens4.10 type vlan id 10", "ens4.10")):
        r = analyse(guide(bash(make, f"ip addr add 10.30.0.1/24 dev {name}")), READER, AUTHOR)
        assert r["finding"] is None and r["reader"]["steps"][0]["state"] == "not judged"


def test_a_missing_tunnel_is_not_turned_into_the_private_interface():
    r = analyse(guide(bash("ip link set wg0 up")), READER, AUTHOR)
    assert "no earlier step creates wg0" in r["finding"]["why"]
    assert r["fixes"] == []


def test_a_test_or_output_after_an_unknown_command_is_not_judged():
    bridge = bash("ip link add br0 type bridge", "ip link set ens4 master br0", "ip addr add 10.30.0.1/24 dev br0")
    for check in (bash("ping -c 1 203.0.113.80", where=" app"), bash("ip -br addr show dev ens4") + expect("ens4 UP")):
        r = walk(guide(bridge, check), READER)
        assert r["finding"] is None and [s["state"] for s in r["steps"]] == ["not judged"] * 2
        assert r["restart"] == "not judged"


def test_a_refused_command_after_an_unknown_one_says_so():
    r = walk(guide(bash("vtysh -c 'conf t'", "nft add rule inet filter input tcp dport 22 accept")), READER)
    assert r["finding"]["kind"] == "command" and "was not judged" in r["finding"]["why"]


def test_an_open_session_that_an_established_rule_keeps_is_not_called_dead():
    start = ("nft add table inet filter", INPUT)
    kept = walk(guide(bash(*start, "nft add rule inet filter input ct state established,related accept", DROP)), READER)
    cut = walk(guide(bash(*start, DROP), bash(SSH)), READER)
    assert kept["finding"]["kind"] == cut["finding"]["kind"] == "lockout"
    assert kept["finding"]["session"] is True and cut["finding"]["session"] is False


def test_the_silent_rule_is_pointed_out_where_it_was_typed():
    text = guide(bash(*UP, "sysctl -w net.ipv4.ip_forward=1", "nft add table ip nat",
                      "nft add chain ip nat postrouting '{ type nat hook postrouting priority 100 ; }'",
                      'nft add rule ip nat postrouting oifname "eth0" masquerade'),
                 bash("ping -c 1 203.0.113.80", where=" app"), before=LAN)
    f = walk(text, READER)["finding"]
    assert "masquerade" in text.split("\n")[f["from_line"]] and f["from_step"] == 1


def test_steps_keep_the_numbers_the_guide_gives_them():
    r = walk("## 0. A\n```bash\nip route show\n```\n## 1. B\n```bash\nip link set eth1 up\n```\n", READER)
    assert [s["number"] for s in r["steps"]] == [0, 1] and r["finding"]["step"] == 1


def test_what_is_partly_stored_is_not_called_not_stored():
    f = walk(guide(bash("sysctl -w net.ipv4.ip_forward=1", "echo 'net.ipv4.ip_forward=1' > /etc/sysctl.d/a.conf",
                        "nft add table inet filter")), READER)["finding"]
    assert "Nothing in the guide" not in f["why"] and len(f["lost"]) == 1
