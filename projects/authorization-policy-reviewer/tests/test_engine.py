import pytest

from authz_review.engine import Store, check, expand_subjects, parse_tuple
from authz_review.schema import SchemaError, excludes, parse_expr, parse_schema

S = parse_schema("""\
definition user {}
definition group {
  relation member: user | group#member
}
definition doc {
  relation owner: user
  relation banned: user
  relation viewer: user | group#member | user:*
  relation parent: doc
  permission view = (viewer + owner + parent->view) - banned
  permission both = owner & viewer
}
""")


def store(*lines):
    return Store(S, [parse_tuple(x) for x in lines])


def test_parse_expr_left_associative_and_arrow():
    assert parse_expr("a + b - c") == ("-", ("+", ("ref", "a"), ("ref", "b")), ("ref", "c"))
    assert parse_expr("p->v") == ("arrow", "p", "v")
    assert [r[1] for r in excludes(parse_expr("(a + b) - banned"))] == ["banned"]


@pytest.mark.parametrize("bad", ["a +", "(a", "a b", "->x"])
def test_parse_errors(bad):
    with pytest.raises(SchemaError):
        parse_expr(bad)


def test_direct_userset_and_nested_group():
    s = store("doc:d#viewer@group:g#member", "group:g#member@group:h#member", "group:h#member@user:ann")
    r = check(s, "doc:d", "view", "user:ann")
    assert r.allowed and any("group:h#member" in p for p in r.proof)
    assert not check(s, "doc:d", "view", "user:bob").allowed
    assert expand_subjects(s, "doc", "d", "viewer") == {"user:ann"}


def test_wildcard_matches_unknown_principal():
    s = store("doc:d#viewer@user:*")
    assert check(s, "doc:d", "view", "user:never-seen").allowed


def test_exclusion_beats_grant():
    s = store("doc:d#owner@user:ann", "doc:d#banned@user:ann")
    assert not check(s, "doc:d", "view", "user:ann").allowed


def test_intersection_needs_both():
    assert not check(store("doc:d#owner@user:ann"), "doc:d", "both", "user:ann").allowed
    assert check(store("doc:d#owner@user:ann", "doc:d#viewer@user:ann"), "doc:d", "both", "user:ann").allowed


def test_expiry():
    s = store("doc:d#viewer@user:ann[expires=10]")
    assert check(s, "doc:d", "view", "user:ann", at=10).allowed
    assert not check(s, "doc:d", "view", "user:ann", at=11).allowed


def test_arrow_and_cycle_flag():
    s = store("doc:a#parent@doc:b", "doc:b#owner@user:ann")
    assert check(s, "doc:a", "view", "user:ann").allowed
    loop = store("doc:a#parent@doc:b", "doc:b#parent@doc:a")
    r = check(loop, "doc:a", "view", "user:ann")
    assert not r.allowed and r.cycle


def test_bad_tuple_rejected():
    with pytest.raises(ValueError):
        parse_tuple("not a tuple")
