import pytest

from cutoff.fortios import Config, ConfigError, Firewall, ip_range

BASE = """
config system interface
 edit "a"
  set ip 10.0.1.1 255.255.255.0
 next
 edit "b"
  set ip 10.0.2.1 255.255.255.0
 next
end
config firewall address
 edit "one"
  set subnet 10.0.1.5/32
 next
 edit "span"
  set type iprange
  set start-ip 10.0.1.4
  set end-ip 10.0.1.6
 next
end
config firewall service custom
 edit "WEB-ALT"
  set tcp-portrange 8080-8081 9000:1024-65535
 next
end
"""


def policy(id, action="accept", src="all", service="ALL", extra=""):
    act = f"set action {action}\n" if action else ""
    return f"""config firewall policy
 edit {id}
  set srcintf "a"
  set dstintf "b"
  set srcaddr "{src}"
  set dstaddr "all"
  {act}  set service "{service}"
  set schedule "always"
  {extra}
 next
end
"""


def decide(text, src="10.0.1.5", port=8080, dst="10.0.2.9"):
    return Firewall(Config().run(BASE + text)).decide(ip_range(src), ip_range(dst), "tcp", port)


def test_first_match_decides():
    text = policy(1, "deny", "one") + policy(2)
    assert decide(text) == ("deny", 1)
    assert decide(text, src="10.0.1.7") == ("accept", 2)
    assert decide(policy(1, src="one"), src="10.0.1.7") == ("deny", None)          # nothing matches: implicit deny


def test_deny_is_the_default_action_and_disabled_policies_do_not_count():
    assert decide(policy(1, action=None)) == ("deny", 1)
    assert decide(policy(1, "deny", extra="set status disable") + policy(2)) == ("accept", 2)


def test_ports_ranges_and_source_ports():
    text = policy(1, service="WEB-ALT")
    assert decide(text, port=8081)[0] == "accept"
    assert decide(text, port=9000)[0] == "accept"
    assert decide(text, port=8082)[0] == "deny"
    assert decide(policy(1, service="SMB"), port=445)[0] == "accept"


def test_a_wide_source_needs_the_whole_policy():
    assert decide(policy(1, src="span"), src="10.0.1.4-10.0.1.6")[0] == "accept"
    assert decide(policy(1, src="one"), src="10.0.1.4-10.0.1.6") == ("unclear", 1)


def test_a_condition_the_reader_cannot_judge_is_unclear_not_ignored():
    assert decide(policy(1, extra='set groups "vendors"')) == ("unclear", 1)
    assert decide(policy(1).replace('"always"', '"night"')) == ("unclear", 1)


def test_change_commands_run_like_on_the_device():
    c = Config().run(BASE + policy(1) + policy(2, "deny"))
    c.run("config firewall policy\n move 2 before 1\nend\n")
    assert list(c.table("firewall policy")) == ["2", "1"]
    c.run('config firewall policy\n edit 1\n  set name "x y"\n  unset comments\n next\n delete 2\nend')
    assert c.table("firewall policy")["1"]["name"] == ["x y"] and "2" not in c.table("firewall policy")


def test_quoted_text_over_several_lines_is_one_value():
    c = Config().run('config system replacemsg\n edit "m"\n  set buffer "line one\nend\nline \\"two\\""\n next\nend\n')
    assert c.table("system replacemsg")["m"]["buffer"] == ['line one\nend\nline "two"']


@pytest.mark.parametrize("text,where", [
    ("config firewall policy\n edit 1\n  set\n next\nend", "line 3"),
    ("config firewall policy\n edit 1\n", "end"),
    ("hello", "line 1"),
    ("config vdom\n edit root\n next\nend", "VDOM"),
    ("config firewall policy\n move 9 before 1\nend", "line 2"),
])
def test_faults_name_the_line(text, where):
    with pytest.raises(ConfigError, match=where):
        Config().run(text)


def test_unknown_object_is_reported():
    with pytest.raises(ConfigError, match="nowhere"):
        decide(policy(1, src="nowhere"))


def test_a_quote_left_open_in_a_long_config_is_refused_fast():
    import time
    start = time.monotonic()
    with pytest.raises(ConfigError, match="not closed"):
        Config().run('config x\nset a "\n' + "b\n" * 100_000)
    assert time.monotonic() - start < 3


def test_a_port_forward_is_read_as_a_condition_this_page_cannot_judge():
    fw = Firewall(Config().run('''config firewall vip
edit "web"
set extip 203.0.113.3
next
end
config firewall policy
edit 3
set srcintf "a"
set dstintf "b"
set srcaddr "all"
set dstaddr "web"
set action accept
set service "HTTPS"
next
end'''))
    assert fw.policies[0]["doubt"] and "address web" in fw.warnings[0]
