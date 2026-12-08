import pytest

from design_to_code_agent import ops
from design_to_code_agent.jsx import ParseError, dumps, find, parse
from design_to_code_agent.sample import SAMPLE_SOURCE

ROOT = parse(SAMPLE_SOURCE)


def test_sample_round_trips_byte_for_byte():
    assert dumps(ROOT) == SAMPLE_SOURCE
    assert dumps(parse(dumps(ROOT))) == SAMPLE_SOURCE


@pytest.mark.parametrize(
    "src",
    ["<A><B></A>", "<A>{x}</A>", '<A b={foo()} />', "<A /><B />", "<A", '<A b="1" b="2" />'],
)
def test_parse_rejects_unsafe_or_broken_input(src):
    with pytest.raises(ParseError):
        parse(src)


def test_set_prop_applies_to_a_copy():
    res = ops.apply(ROOT, {"kind": "set_prop", "node": "cta", "prop": "size", "value": "lg"}, "designer")
    assert res.ok and find(res.root, "cta")[0].props["size"] == "lg"
    assert find(ROOT, "cta")[0].props["size"] == "md"


@pytest.mark.parametrize(
    "op,code",
    [
        ({"kind": "set_prop", "node": "cta", "prop": "color", "value": "red"}, "unknown_prop"),
        ({"kind": "set_prop", "node": "cta", "prop": "size", "value": "huge"}, "bad_value"),
        ({"kind": "set_prop", "node": "cta", "prop": "id", "value": "x"}, "protected_prop"),
        ({"kind": "set_prop", "node": "nope", "prop": "size", "value": "lg"}, "unknown_node"),
        ({"kind": "set_text", "node": "plans", "text": "x"}, "not_text_node"),
        ({"kind": "set_text", "node": "cta", "text": "<script>"}, "bad_value"),
        ({"kind": "set_text", "node": "cta", "text": "{alert(1)}"}, "bad_value"),
        ({"kind": "remove", "node": "page"}, "root"),
        ({"kind": "insert", "parent": "plan-pro", "tag": "Script"}, "unknown_tag"),
        ({"kind": "insert", "parent": "plan-pro", "tag": "Row"}, "bad_nesting"),
        ({"kind": "insert", "parent": "plan-pro", "tag": "Badge", "props": {"style": "x"}}, "unknown_prop"),
        ({"kind": "insert", "parent": "plan-pro", "tag": "Badge", "props": {"id": "cta"}}, "bad_value"),
        ({"kind": "delete", "node": "cta"}, "malformed"),
        ("rm -rf", "malformed"),
    ],
)
def test_every_unsafe_operation_is_blocked(op, code):
    res = ops.apply(ROOT, op, "engineer")
    assert not res.ok and res.code == code


@pytest.mark.parametrize(
    "op",
    [
        {"kind": "set_prop", "node": "pay", "prop": "size", "value": "sm"},
        {"kind": "set_text", "node": "pay", "text": "Free money"},
        {"kind": "set_text", "node": "legal-text", "text": "No terms"},
        {"kind": "remove", "node": "legal"},
        {"kind": "insert", "parent": "checkout", "tag": "Badge", "text": "x"},
        {"kind": "set_prop", "node": "checkout", "prop": "owner", "value": "design"},
    ],
)
def test_designer_cannot_touch_engineering_owned_nodes(op):
    assert ops.apply(ROOT, op, "designer").code == "locked"
    assert ops.apply(ROOT, op, "engineer").ok


def test_owner_cannot_be_set_on_a_new_node_by_designer():
    op = {"kind": "insert", "parent": "plan-pro", "tag": "Badge", "props": {"owner": "engineering"}}
    assert ops.apply(ROOT, op, "designer").code == "protected_prop"


def test_insert_assigns_fresh_ids_and_position():
    op = {"kind": "insert", "parent": "plan-pro", "tag": "Badge", "text": "Hot", "index": 0}
    first = ops.apply(ROOT, op, "designer")
    second = ops.apply(first.root, op, "designer")
    assert first.touched == "badge-1" and second.touched == "badge-2"
    assert find(first.root, "plan-pro")[0].children[0].tag == "Badge"


def test_node_limit():
    tree = ROOT
    op = {"kind": "insert", "parent": "plan-pro", "tag": "Badge", "text": "x"}
    for _ in range(200):
        res = ops.apply(tree, op, "designer")
        if not res.ok:
            assert res.code == "too_large"
            return
        tree = res.root
    raise AssertionError("limit never reached")
