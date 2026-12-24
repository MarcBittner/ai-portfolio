import pytest
from helpers import change, lab_input

from twotunnel import commands, parse, plan, rules
from twotunnel.model import InputError
from twotunnel.tunnels import Lab


def status(s, rule):
    return next(r for r in rules.check(Lab(s)) if r["id"] == rule)


def test_sample_fails_exactly_the_planted_rules():
    failed = {r["id"] for r in rules.check(Lab(lab_input())) if r["status"] == "fail"}
    assert failed == {"offers", "cas", "trust", "cold", "life", "black", "mtu"}


@pytest.mark.parametrize("box, cmds, rule, want", [
    ("A-outer", "line vty 0 4\n transport input ssh telnet", "mgmt", "fail"),
    ("A-outer", "crypto pki trustpoint OUTER-CA\n revocation-check crl none", "crl", "fail"),
    ("B-inner", "set security pki ca-profile INNER-CA revocation-check disable", "crl", "fail"),
    ("A-outer", "interface Tunnel10\n ip mtu 1476", "mtu", "fail"),
    ("A-outer", "interface GigabitEthernet1\n no ip access-group BLACK-IN in", "black", "fail"),
    ("A-inner", "set security ike gateway HARBOR version v1-only", "auth", "fail"),
    ("A-inner", "delete security ike gateway HARBOR version", "auth", "check"),
    ("A-outer", "ip access-list extended BLACK-IN\n 15 permit udp any eq isakmp any", "black", "fail"),
    ("A-outer", "crypto ikev2 profile OUTER\n lifetime 86401", "life", "fail"),
    ("A-outer", "crypto ikev2 profile OUTER\n ivrf SOMETHING", "unread", "check"),
])
def test_one_change_moves_one_rule(box, cmds, rule, want):
    assert status(change(lab_input(), box, cmds), rule)["status"] == want


def test_same_maker_at_a_site_needs_proof():
    s = lab_input()
    s["boxes"]["A-outer"] = dict(s["boxes"]["A-inner"])
    assert status(s, "makers")["status"] == "check"


def test_limits_are_the_readers():
    s = lab_input()
    s["limits"]["esp_hours"] = 24
    assert status(s, "life")["status"] == "pass"


def test_findings_point_at_the_line_they_quote():
    s = lab_input()
    for r in rules.check(Lab(s)):
        for f in r["findings"]:
            assert 0 < f["line"] <= len(s["boxes"][f["box"]]["config"].splitlines())
    acl = status(s, "black")["findings"][0]
    assert s["boxes"]["B-outer"]["config"].splitlines()[acl["line"] - 1].strip() == "permit tcp any any eq 22"


@pytest.mark.parametrize("text", ["", "hello", "security {\n ike {\n }\n}", "set system host-name x\nset interfaces a unit",
                                  "hostname x\ninterface Gi1\n ip address 999.1.1.1 255.255.255.0"])
def test_unusable_config_is_an_input_error_or_reads_without_a_crash(text):
    try:
        parse.parse(text)
    except InputError as e:
        assert str(e)


def test_no_config_line_cut_short_can_crash_the_reader():
    memo = {}  # The certificates are the same in every round.
    for key, box in lab_input()["boxes"].items():
        lines = box["config"].splitlines()
        for i, ln in enumerate(lines):
            words = ln.split(" ")
            for n in range(1, len(words)):
                s = lab_input()
                s["boxes"][key]["config"] = "\n".join([*lines[:i], " ".join(words[:n]), *lines[i + 1:]])
                try:
                    rules.check(Lab(s, memo))
                    if n == len(words) - 1:
                        plan.build(s, memo)
                except InputError:
                    pass


def test_damaged_or_private_pem_is_refused():
    for bad, word in ((lambda p: p.replace("MII", "AAA", 1), "read"),
                      (lambda p: p.replace("# local OUTER-CA\n", ""), "line above"),
                      (lambda p: p.replace("CERTIFICATE", "EC PRIVATE KEY"), "private key"),
                      (lambda p: p.replace("-----END CERTIFICATE-----", "", 1), "END line|cannot be read")):
        s = lab_input()
        s["boxes"]["A-outer"]["pem"] = bad(s["boxes"]["A-outer"]["pem"])
        with pytest.raises(InputError, match=word):
            Lab(s)


def test_commands_merge_like_the_box_does():
    cfg = lab_input()["boxes"]["B-outer"]["config"]
    typed = commands.run(cfg, "interface Tunnel10\nip mtu 1390\nexit\nip access-list extended BLACK-IN\n25 deny tcp any any")
    assert " ip mtu 1390" in typed and " ip mtu 1400" not in typed
    acl = [ln.strip() for ln in typed.splitlines() if " tcp any any" in ln]
    assert acl == ["25 deny tcp any any", "30 permit tcp any any eq 22"]
    for bad in ("ip mtu 1390", "interface Tunnel10\n no shutdown now"):
        with pytest.raises(InputError):
            commands.run(cfg, bad)
    junos = lab_input()["boxes"]["A-inner"]["config"]
    both = commands.run(junos, "set security pki trusted-ca-group INNER-TRUST ca-profiles [ INNER-CA OUTER-CA ]")
    assert both.count("INNER-TRUST ca-profiles") == 2
    for bad in ("delete security ike policy NONE", "show version"):
        with pytest.raises(InputError):
            commands.run(junos, bad)
