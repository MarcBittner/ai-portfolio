from guiderun.host import Machine
from guiderun.walk import analyse, walk

AUTHOR = Machine("Author", "eth0", "eth1", True, True)
READER = Machine("Reader", "ens3", "ens4", False, False)


def guide(*steps, before="- You are root."):
    text = f"# Test guide\n\n## Before you start\n\n{before}\n"
    for n, body in enumerate(steps, 1):
        text += f"\n## {n}. Step {n}\n\n{body}\n"
    return text


def bash(*lines, where=""):
    return "```bash" + where + "\n" + "\n".join(lines) + "\n```\n"


def expect(*lines):
    return "```text\n" + "\n".join(lines) + "\n```\n"


FILTER = ("nft add table inet filter", "nft add chain inet filter input '{ type filter hook input priority 0 ; policy drop ; }'")
SSH = "nft add rule inet filter input tcp dport 22 accept"


def states(text, machine):
    return [s["state"] for s in walk(text, machine)["steps"]]


def test_a_name_from_the_authors_machine_stops_the_reader_only():
    text = guide(bash("ip addr add 10.30.0.1/24 dev eth1"), bash("sysctl -w net.ipv4.ip_forward=1"))
    assert states(text, AUTHOR) == ["ok", "ok"]
    assert states(text, READER) == ["stuck", "not reached"]
    f = analyse(text, READER, AUTHOR)
    assert f["finding"]["kind"] == "device" and "eth1" in f["finding"]["title"]
    fixed = f["fixes"][0]["guide"]
    assert "dev <lan>" in fixed and "eth1" not in fixed
    assert "`<lan>`" in fixed.split("## 1.")[0], "the name is explained before the first step"
    assert states(fixed, READER) == ["ok", "ok"] and states(fixed, AUTHOR) == ["ok", "ok"]


def test_a_placeholder_nobody_explained():
    text = guide(bash("ip link set <inside> up"))
    f = analyse(text, READER, AUTHOR)
    assert f["finding"]["kind"] == "placeholder"
    assert any(states(x["guide"], READER) == ["ok"] for x in f["fixes"])


def test_the_output_shown_in_the_guide_is_compared():
    down = guide(bash("ip addr add 10.30.0.1/24 dev <lan>", "ip -4 -br addr show dev <lan>") + expect("<lan>  UP  10.30.0.1/24"),
                 before="- `<lan>`: the private interface")
    f = analyse(down, READER, AUTHOR)
    assert f["finding"]["kind"] == "output"
    assert "ip link set <lan> up" in f["fixes"][0]["guide"]
    assert states(f["fixes"][0]["guide"], READER) == ["ok"]


def test_a_policy_that_drops_before_the_rule_locks_out_ssh_but_not_a_console():
    text = guide(bash(*FILTER), bash(SSH))
    assert states(text, AUTHOR) == ["ok", "ok"]
    assert states(text, READER) == ["locked out", "not reached"]
    f = analyse(text, READER, AUTHOR)
    assert f["finding"]["kind"] == "lockout"
    # Moving the chain below the rule cannot work: the rule needs the chain. The policy has to come last.
    assert any("No such file or directory" in t["result"] for t in f["tried"])
    fixed = f["fixes"][0]["guide"]
    assert fixed.index("policy accept") < fixed.index("dport 22") < fixed.index("policy drop")
    assert states(fixed, READER) == ["ok", "ok"]


def test_a_repair_may_not_break_the_guide_for_the_author():
    for step in (bash(*FILTER), bash(*FILTER, SSH)):
        f = analyse(guide(step, bash(SSH)), READER, AUTHOR)
        for fix in f["fixes"]:
            assert walk(fix["guide"], AUTHOR)["finding"]["kind"] == "restart"


def test_a_command_that_only_has_to_come_later_is_moved():
    text = guide(bash("nft add table inet filter",
                      "nft add chain inet filter input '{ type filter hook input priority 0 ; policy accept ; }'"),
                 bash("nft add chain inet filter input '{ policy drop ; }'"), bash(SSH))
    f = analyse(text, READER, AUTHOR)
    fixed = f["fixes"][0]["guide"]
    assert "after step 3" in f["fixes"][0]["label"]
    assert fixed.index("dport 22") < fixed.index("policy drop")
    assert walk(fixed, READER)["finding"]["kind"] == "restart"


def test_when_no_rule_ever_allows_ssh_the_rule_is_added():
    f = analyse(guide(bash(*FILTER)), READER, AUTHOR)
    assert "tcp dport 22 accept" in f["fixes"][0]["guide"]
    assert states(f["fixes"][0]["guide"], READER) == ["ok"]


def test_a_route_that_takes_the_answer_away():
    text = guide(bash("ip addr add 10.30.0.1/24 dev ens4", "ip link set ens4 up"),
                 bash("ip route replace default via 10.30.0.2"))
    f = analyse(text, READER, AUTHOR)
    assert f["finding"]["kind"] == "lockout" and "203.0.113.50" in f["finding"]["why"]
    assert states(f["fixes"][0]["guide"], READER) == ["ok", "ok"]


NAT = ("ip addr add 10.30.0.1/24 dev <lan>", "ip link set <lan> up", "sysctl -w net.ipv4.ip_forward=1", "nft add table ip nat",
       "nft add chain ip nat postrouting '{ type nat hook postrouting priority 100 ; }'")
PING = bash("ping -c 3 203.0.113.80", where=" app") + expect("3 packets transmitted, 3 received, 0% packet loss")
LAN = "- `<lan>`: the private interface"


def test_a_wrong_name_in_a_rule_gives_no_error_and_shows_up_later():
    text = guide(bash(*NAT, 'nft add rule ip nat postrouting oifname "eth0" masquerade'), PING, before=LAN)
    r = walk(text, READER)
    assert [s["state"] for s in r["steps"]] == ["ok", "stuck"]
    assert r["finding"]["kind"] == "device" and "eth0" in r["finding"]["title"] and r["finding"]["from_step"] == 1
    fixed = analyse(text, READER, AUTHOR)["fixes"][0]["guide"]
    assert 'oifname "<wan>"' in fixed and states(fixed, READER) == ["ok", "ok"]


def test_missing_forwarding_and_missing_return_rule_are_named():
    nat = [x for x in NAT if "sysctl" not in x] + ['nft add rule ip nat postrouting oifname "ens3" masquerade']
    f = analyse(guide(bash(*nat), PING, before=LAN), READER, AUTHOR)
    assert "ip_forward" in f["finding"]["why"]
    assert states(f["fixes"][0]["guide"], READER) == ["ok", "ok"]

    forward = ("nft add table inet filter", "nft add chain inet filter forward '{ type filter hook forward priority 0 ; policy drop ; }'",
               'nft add rule inet filter forward iifname "ens4" oifname "ens3" accept')
    nat = [*NAT, 'nft add rule ip nat postrouting oifname "ens3" masquerade']
    f = analyse(guide(bash(*nat), bash(*forward), PING, before=LAN), READER, AUTHOR)
    assert "answer" in f["finding"]["why"]
    assert "ct state established,related accept" in f["fixes"][0]["guide"]
    assert states(f["fixes"][0]["guide"], READER) == ["ok", "ok", "ok"]


def test_what_a_restart_wipes_out_and_the_step_that_keeps_it():
    text = guide(bash(*NAT, 'nft add rule ip nat postrouting oifname "<wan>" masquerade'), PING,
                 before=LAN + "\n- `<wan>`: the interface to the internet")
    f = analyse(text, READER, AUTHOR)
    assert f["finding"]["kind"] == "restart"
    assert len(f["finding"]["lost"]) == 4  # the address, the link, forwarding, the rules
    fixed = f["fixes"][0]["guide"]
    assert "## 3. " in fixed and "/etc/netplan/" in fixed
    done = analyse(fixed, READER, AUTHOR)
    assert done["finding"] is None and done["reader"]["restart"] == "ok"
    assert walk(fixed, AUTHOR)["finding"] is None


def test_a_command_the_model_does_not_know_is_not_judged():
    r = walk(guide(bash("vtysh -c 'show bgp summary'")), READER)
    assert r["steps"][0]["state"] == "not judged"
    assert r["finding"] is None


def test_an_expected_failure_is_no_problem():
    text = guide(bash("ping -c 1 203.0.113.80", where=" app") + expect("1 packets transmitted, 0 received"))
    assert states(text, READER) == ["ok"]


def test_text_without_steps_and_strange_text():
    for text in ("", "just words", "# T\n\n## 1. A\n\nno commands", "```bash\nip addr", "## 1. A\n```bash\n" + "ip a\n" * 50 + "```",
                 "## 1. A\n```bash\ncat > /etc/netplan/a.yaml <<EOF\nnetwork: [1\nEOF\nnetplan apply\n```"):
        analyse(text, READER, AUTHOR)
