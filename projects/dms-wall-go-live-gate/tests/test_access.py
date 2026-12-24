import pytest
from firm import firm

from wallgate.access import Sec, View, decide
from wallgate.bundle import parse


def sec(default="private", entries=(), exclude=(), only=()):
    return Sec(default, tuple(entries), tuple(exclude), tuple(only))


# Worked out by hand from the rule order: wall, own entry, group no-access, group grant, default.
@pytest.mark.parametrize("groups, security, allowed", [
    (set(), sec("public"), True),
    (set(), sec("private"), False),
    ({"DEAL"}, sec("private", [("g", "DEAL", "read")]), True),
    ({"DEAL", "TEMPS"}, sec("private", [("g", "DEAL", "full"), ("g", "TEMPS", "none")]), False),
    ({"TEMPS"}, sec("private", [("u", "ann", "read"), ("g", "TEMPS", "none")]), True),
    ({"DEAL"}, sec("public", [("u", "ann", "none"), ("g", "DEAL", "full")]), False),
    ({"SCREEN"}, sec("public", [("u", "ann", "full")], [("g", "SCREEN")]), False),
    (set(), sec("public", [], [], [(("u", "bob"),)]), False),
    ({"TEAM"}, sec("public", [], [], [(("g", "TEAM"),)]), True),
    ({"TEAM"}, sec("private", [], [], [(("g", "TEAM"),)]), False),
    ({"TEAM"}, sec("public", [], [], [(("g", "TEAM"),), (("u", "bob"),)]), False),
])
def test_rule_order(groups, security, allowed):
    assert decide("ann", groups, security)[0] is allowed


def found(files):
    """{(person, document): (kind, causes)} for every pair where the two sides disagree."""
    return {(f.person, d): (f.kind, f.causes) for f in View(parse(files)).findings() for d in f.docs}


def test_the_small_firm_agrees_on_both_sides():
    assert found(firm()) == {}


def test_nested_screen_group_is_a_breach_when_the_library_keeps_direct_members_only():
    f = firm(connector=[('"expand_nested_groups": true', '"expand_nested_groups": false')],
             library_groups=[("SCREEN,cat\n", ""), ("EVERYONE,ann\nEVERYONE,bob\nEVERYONE,cat\n", "")])
    assert found(f) == {("cat", "D-1"): ("breach", ("nested_groups",))}


def test_nested_grant_group_hides_documents():
    f = firm(security=[("g:DEAL=read", "g:EVERYONE=read")], index=[("g:DEAL=read", "g:EVERYONE=read")],
             library_groups=[("EVERYONE,cat\n", "")],
             connector=[('"expand_nested_groups": true', '"expand_nested_groups": false')])
    assert found(f) == {("cat", "D-2"): ("missing", ("nested_groups",))}


def test_wall_raised_after_the_copy_was_taken():
    f = firm(index=[("public,,g:SCREEN,", "public,,,")])
    assert found(f) == {("cat", "D-1"): ("breach", ("old_permissions",))}


def test_only_wall_that_locks_out_the_service_user_leaves_the_old_copy_searchable():
    f = firm(walls=[("exclude,g:SCREEN", "only,g:DEAL")], index=[("public,,g:SCREEN,", "public,,,")])
    assert found(f) == {("cat", "D-1"): ("breach", ("locked_out",))}


def test_left_the_group_but_not_the_library_copy():
    f = firm(groups=[("DEAL,u:bob\n", "")])
    assert found(f) == {("bob", "D-2"): ("breach", ("old_groups",))}


def test_two_causes_are_both_named_when_neither_fix_is_enough_alone():
    # The document was open to all; now EVERYONE is barred. The library has the old copy and does not
    # know that cat belongs to EVERYONE through LATERALS.
    f = firm(security=[("private,g:DEAL=read", "public,g:EVERYONE=none")],
             index=[("private,g:DEAL=read", "public,")], library_groups=[("EVERYONE,cat\n", "")],
             connector=[('"expand_nested_groups": true', '"expand_nested_groups": false')])
    assert found(f)[("cat", "D-2")] == ("breach", ("old_permissions", "nested_groups"))
    assert found(f)[("ann", "D-2")] == ("breach", ("old_permissions",))


def test_can_sign_in_but_sees_nothing():
    f = firm(accounts=[("cat@firm.example,cat", "cat@firm.example,")], walls=[("g:SCREEN", "u:bob")],
             index=[("g:SCREEN", "u:bob")])
    assert found(f) == {("cat", "D-1"): ("missing", ("unmapped",))}


def test_recycled_login_opens_someone_elses_documents():
    f = firm(accounts=[("cat@firm.example,cat", "cat@firm.example,ann")])
    assert found(f) == {("cat", "D-1"): ("breach", ("wrong_mapping",)), ("cat", "D-2"): ("breach", ("wrong_mapping",))}


def test_disabled_in_the_dms_but_still_searching():
    f = firm(users=[("bob@firm.example,active", "bob@firm.example,disabled")])
    assert found(f) == {("bob", d): ("breach", ("disabled",)) for d in ("D-1", "D-2")}


def test_login_without_any_dms_user_must_find_nothing():
    f = firm(directory=[("", "e9,guest@firm.example,active,yes\n")],
             accounts=[("", "guest@firm.example,ann,active\n")])
    assert found(f) == {("guest@firm.example", d): ("breach", ("disabled",)) for d in ("D-1", "D-2")}


def test_someone_who_left_the_firm_cannot_sign_in_so_is_no_breach():
    f = firm(users=[("bob@firm.example,active", "bob@firm.example,disabled")],
             directory=[("bob@firm.example,active", "bob@firm.example,disabled")])
    assert found(f) == {}


def test_not_assigned_and_no_account():
    f = firm(directory=[("ann@firm.example,active,yes", "ann@firm.example,active,no")],
             accounts=[("bob@firm.example,bob,active\n", "")])
    assert {k[0]: v for k, v in found(f).items()} == {
        "ann": ("missing", ("not_assigned",)), "bob": ("missing", ("no_account",))}


@pytest.mark.parametrize("log, cause", [
    ("", "not_indexed"),
    ('{"op":"list_documents","workspace":"WS-1","from":"D-1","to":"D-4","status":429,"request_id":"r1"}', "skipped"),
    ('{"op":"list_documents","workspace":"WS-1","from":"D-1","to":"D-4","status":429,"request_id":"r1"}\n'
     '{"op":"list_documents","workspace":"WS-1","from":"D-1","to":"D-4","status":200,"request_id":"r2"}',
     "not_indexed"),
    ('{"op":"list_documents","workspace":"WS-1","from":"D-2","to":"D-4","status":429,"request_id":"r1"}',
     "not_indexed"),
])
def test_why_a_document_is_not_in_the_index(log, cause):
    f = firm(index=[("D-1,ready,public,,g:SCREEN,,2026-03-02T00:00:00Z\n", "")], sync=[("", log)])
    assert found(f) == {(p, "D-1"): ("missing", (cause,)) for p in ("ann", "bob")}


def test_service_user_without_access():
    f = firm(security=[("; u:svc=read", "")], index=[("D-2,ready", "D-9,ready")])
    f["index.csv"] = "\n".join(x for x in f["index.csv"].splitlines() if not x.startswith("D-9")) + "\n"
    assert found(f) == {(p, "D-2"): ("missing", ("no_service_access",)) for p in ("ann", "bob")}


def test_text_extraction_failed():
    f = firm(index=[("D-2,ready", "D-2,failed")])
    assert found(f) == {(p, "D-2"): ("missing", ("index_failed",)) for p in ("ann", "bob")}


def test_document_outside_the_scope_is_only_a_problem_when_it_can_be_found():
    f = firm(connector=[('"WS-1", "WS-2"', '"WS-1"')], groups=[("DEAL,u:bob\n", "")])
    assert found(f) == {("bob", "D-2"): ("breach", ("old_groups",))}


def test_ids_are_compared_without_regard_to_case():
    assert found(firm(groups=[("SCREEN,g:LATERALS", "Screen,g:laterals")], index=[("D-2,", "d-2,")],
                      accounts=[("ann@firm", "Ann@Firm")])) == {}


def test_groups_that_contain_each_other_do_not_loop():
    v = View(parse(firm(groups=[("", "LATERALS,g:SCREEN\n")])))
    assert v.groups["cat"] == {"LATERALS", "SCREEN", "EVERYONE"}
