"""Rule files read by hand: what each packet meets, and what is refused instead of guessed."""
from ipaddress import IPv4Address

import kernel_check
import pytest

from defaultdeny.faults import Bad
from defaultdeny.nft import Box, follow, read_rules
from defaultdeny.spans import both, minus, outside, say_addresses, spans

HOST = int(IPv4Address("10.0.0.9"))


def base(rules: str, policy: str = "drop", more: str = "") -> str:
    return f"table inet filter {{\n{more}\nchain input {{\ntype filter hook input priority 0; policy {policy};\n{rules}\n}}\n}}\n"


def verdict(text: str, src: str = "10.0.0.1", port: int = 22, proto: str = "tcp", iface: str = "eth0"):
    ip = int(IPv4Address(src))
    [end] = follow(read_rules(text), HOST, Box(((ip, ip),), ((port, port),), proto, iface))
    return end.accepted, end.line


def refused(text: str) -> tuple[int, str]:
    with pytest.raises(Bad) as e:
        r = read_rules(text)
        follow(r, HOST, Box(((1, 1),), ((1, 1),), "tcp", "eth0"))
    return e.value.line, e.value.text


def test_ranges():
    assert spans([(5, 9), (1, 4), (12, 12)]) == ((1, 9), (12, 12))
    assert both(((1, 9), (20, 30)), ((8, 22),)) == ((8, 9), (20, 22))
    assert outside(((0, 5), (9, 10)), 0, 12) == ((6, 8), (11, 12))
    assert minus(((1, 10),), ((4, 5), (10, 10))) == ((1, 3), (6, 9))
    assert say_addresses(((0x0A000000, 0x0A0000FF), (0x0B000001, 0x0B000001))) == "10.0.0.0/24, 11.0.0.1"


def test_first_match_wins_and_the_policy_ends_it():
    t = base("ip saddr 10.0.0.1 tcp dport 22 drop\ntcp dport 22 accept")
    assert verdict(t) == (False, 5)
    assert verdict(t, src="10.0.0.2") == (True, 6)
    assert verdict(t, port=23) == (False, 4)


def test_established_says_nothing_about_a_new_connection():
    assert verdict(base("ct state established,related accept")) == (False, 4)
    assert verdict(base("ct state { new, established } accept")) == (True, 5)
    assert verdict(base("ct state != new accept\nct state invalid accept")) == (False, 4)


def test_chains_jump_return_and_goto():
    side = "chain side {\ntcp dport 22 return\ntcp dport 80 accept\n}"
    assert verdict(base("jump side\ntcp dport 22 accept", more=side)) == (True, 9)
    assert verdict(base("goto side\ntcp dport 22 accept", more=side)) == (False, 7)
    assert verdict(base("jump side", more=side), port=80) == (True, 4)


def test_two_input_chains_must_both_accept():
    second = "chain late {\ntype filter hook input priority 10; policy accept;\ntcp dport 22 drop\n}"
    assert verdict(base("accept", more=second)) == (False, 4)
    assert verdict(base("accept", more=second), port=80)[0]


def test_sets_names_and_negation():
    t = "define office = { 10.0.0.0/30, 10.1.0.0-10.1.0.9 }\n" + base("ip saddr $office tcp dport != { ssh, 80-90 } accept")
    assert verdict(t, port=443)[0] and not verdict(t)[0] and not verdict(t, port=85)[0]
    assert verdict(t, src="10.1.0.9", port=1)[0] and not verdict(t, src="10.1.0.10", port=1)[0]


def test_every_part_ends_in_one_place():
    r = read_rules(base("ip saddr 10.0.0.0/8 tcp dport 1000-2000 accept\ntcp dport 1500 accept"))
    ends = follow(r, HOST, Box(((0, 2**32 - 1),), ((0, 65535),), "tcp", "eth0"))
    assert sum(sum(b - a + 1 for a, b in e.box.src) * sum(b - a + 1 for a, b in e.box.ports) for e in ends) == 2**32 * 65536


@pytest.mark.parametrize("rule, says", [
    ("tcp sport 22 accept", "Source ports"),
    ("tcp dport 22 limit rate 3/minute accept", "how fast"),
    ("tcp dport 99999 accept", "not a port"),
    ("ip saddr 10.0.0.300 accept", "not an IPv4"),
    ("ip saddr @gone accept", "not written above"),
    ("jump nowhere", "no chain"),
    ("meta mark 5 accept", "not read here"),
    ("accept tcp dport 22", "after the verdict"),
    ("fib saddr type local accept", "not read here"),
])
def test_what_is_not_understood_is_refused_with_its_line(rule, says):
    line, text = refused(base(rule))
    assert line == 5 and says in text


def test_a_limit_on_ping_does_not_matter_to_tcp():
    assert verdict(base("icmp type echo-request limit rate 5/second accept\ntcp dport 22 accept")) == (True, 6)
    assert verdict(base("limit rate 5/second icmp type echo-request accept\ntcp dport 22 accept")) == (True, 6)


def test_broken_files():
    assert "circle" in refused(base("jump a", more="chain a {\njump b\n}\nchain b {\njump a\n}"))[1]
    assert "closing bracket" in refused("table inet filter {\nchain input {\n")[1]
    assert "stop nothing" in refused("table inet filter {\n}\n")[1]
    assert refused('include "more.nft"\n')[0] == 1
    assert "not expected" in refused("table inet x { ` }")[1]
    assert "prerouting" in refused(base("accept", more="chain p {\ntype filter hook prerouting priority 0;\n}"))[1]
    assert "output" in refused(base("accept", more="chain o {\ntype filter hook output priority 0; policy drop;\n}"))[1]


def test_rules_that_split_too_much_are_refused():
    many = "\n".join(f"ip saddr 10.{i}.0.0/16 tcp dport {i * 100 + 1}-{i * 100 + 50} counter" for i in range(200))
    assert verdict(base(many + "\naccept"))[0]
    nested = "\n".join(f"chain c{i} {{\n" + f"jump c{i + 1}\n" * 9 + "}" for i in range(12)) + "\nchain c12 {\ntcp dport 2 accept\n}"
    assert "too many parts" in refused(base("jump c0", more=nested))[1]


@pytest.mark.skipif(not kernel_check.can_run(), reason="needs root, nft and ip")
def test_the_kernel_agrees():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, kernel_check.__file__, "25", "7"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
