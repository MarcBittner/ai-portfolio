import pytest
from helpers import conf

from holdesk.conf import ConfError, parse


def test_reads_nested_blocks_inline_blocks_and_quotes():
    c = parse('ltm pool /Common/p {\n  monitor min 1 of { /Common/a /Common/b }\n  description "a } b"\n  members { }\n}\n')
    pool = c.get("ltm pool", "/Common/p")
    assert pool.value("description") == "a } b"
    assert pool.block("members") == []
    assert pool.line == 1


def test_rule_bodies_stay_raw_even_with_quotes_and_escaped_braces():
    text = 'ltm rule /Common/r {\nwhen HTTP_REQUEST { log local0. "it\'s \\{ odd" }\n# don"t\n}\nltm pool /Common/p { }\n'
    c = parse(text)
    assert "odd" in c.get("ltm rule", "/Common/r").text
    assert c.get("ltm pool", "/Common/p").line == 5


def test_names_without_a_partition_mean_common():
    assert parse("ltm pool web { }").get("ltm pool", "/Common/web")


def test_unclosed_block_names_its_line():
    with pytest.raises(ConfError, match="line 2"):
        parse("ltm pool /Common/a { }\nltm pool /Common/b {\n members {\n }\n")


@pytest.mark.parametrize("text", ["", "hello there", "}", '{"json": true}', "ltm pool /Common/a {" * 3000])
def test_text_that_is_not_a_configuration_is_refused(text):
    with pytest.raises(ConfError):
        parse(text)


def test_deep_nesting_is_refused_not_crashed():
    pool = parse("ltm pool /Common/a {" + "x {" * 5000 + "}" * 5001).get("ltm pool", "/Common/a")
    with pytest.raises(ConfError, match="deep"):
        pool.block("x")


def test_a_later_object_replaces_an_earlier_one():
    c = parse(conf(cert=1) + "sys file ssl-cert a.crt {\n expiration-date 99\n}\n")
    assert c.get("sys file ssl-cert", "/Common/a.crt").value("expiration-date") == "99"


def test_render_without_changes_returns_the_same_text():
    assert parse(conf(waf="enabled", rule=True)).render() == conf(waf="enabled", rule=True)
