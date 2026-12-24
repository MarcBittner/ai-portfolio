from firm import firm

from wallgate.access import View
from wallgate.bundle import dump, parse
from wallgate.fixes import apply, plan, score, sync_hours, wanted

DIRECT_ONLY = {
    "connector": [('"expand_nested_groups": true', '"expand_nested_groups": false')],
    "library_groups": [("SCREEN,cat\n", ""), ("EVERYONE,ann\nEVERYONE,bob\nEVERYONE,cat\n", "")]}
LOCKED_OUT = {"walls": [("exclude,g:SCREEN", "only,g:DEAL")], "index": [("public,,g:SCREEN,", "public,,,")]}


def test_a_clean_firm_needs_nothing():
    b = parse(firm())
    assert wanted(b, 4) == {} and plan(b, 4) == []


def test_reading_missing_documents_before_opening_nested_groups_adds_a_breach():
    # D-1 is missing for ann and bob. Once read, cat finds it too: the library does not see that cat is screened.
    b = parse(firm(**DIRECT_ONLY, index=[("D-1,ready,public,,g:SCREEN,,2026-03-02T00:00:00Z\n", "")]))
    assert score(b) == (0, 2)
    assert score(apply(b, "read_missing")) == (1, 0)
    assert score(apply(apply(b, "expand_groups"), "read_missing")) == (0, 0)


def test_plan_puts_the_group_repair_first():
    steps = plan(parse(firm(**DIRECT_ONLY, index=[("D-1,ready,public,,g:SCREEN,,2026-03-02T00:00:00Z\n", "")])), 4)
    assert [s["fix"] for s in steps] == ["expand_groups", "read_missing"]
    assert (steps[-1]["breach"], steps[-1]["missing"]) == (0, 0)


def test_permission_sync_cannot_repair_a_wall_that_shut_out_the_service_user():
    b = parse(firm(**LOCKED_OUT))
    assert score(b) == (1, 0)
    assert score(apply(b, "permission_sync")) == (1, 0)
    assert score(apply(b, "admit_service:WS-1")) == (0, 0)
    held = apply(b, "hold:WS-1")
    assert score(held) == (0, 0) and "D-1" not in held.index and held.connector["held_back"] == ["WS-1"]


def test_admitting_the_service_user_admits_nobody_else():
    b = parse(firm(**LOCKED_OUT))
    after = apply(b, "admit_service:WS-1")
    before = {(p, d) for p in View(b).people for d in View(b).documents if View(b).allowed(p, d)}
    assert {(p, d) for p in View(after).people for d in View(after).documents if View(after).allowed(p, d)} == before


def test_a_wall_that_names_the_service_user_is_left_alone():
    b = parse(firm(walls=[("g:SCREEN", "g:SCREEN; u:svc")], index=[("D-1,ready", "D-1,ready")]))
    assert dump(apply(b, "admit_service:WS-1")) == dump(b)


def test_permission_sync_takes_over_walls_and_groups():
    b = parse(firm(index=[("public,,g:SCREEN,", "public,,,")], groups=[("DEAL,u:bob\n", "")]))
    assert score(b) == (2, 0)
    assert score(apply(b, "permission_sync")) == (0, 0)


def test_identity_repairs():
    b = parse(firm(users=[("cat@firm.example", "cat@old.example")],
                   accounts=[("cat@firm.example,cat", "cat@firm.example,"),
                             ("bob@firm.example,bob", "bob@firm.example,ann")],
                   walls=[("g:SCREEN", "u:bob")], index=[("g:SCREEN", "u:bob")]))
    assert score(b) == (1, 1)
    assert score(apply(b, "rematch")) == (0, 1)
    fixed = apply(b, "fix_sso")
    assert fixed.users["cat"].sso_id == "cat@firm.example" and score(fixed) == (1, 0)


def test_suspend_and_provision():
    b = parse(firm(users=[("bob@firm.example,active", "bob@firm.example,disabled")],
                   directory=[("ann@firm.example,active,yes", "ann@firm.example,active,no")]))
    assert score(b) == (2, 2)
    assert score(apply(b, "suspend")) == (0, 2)
    assert score(apply(b, "provision")) == (2, 0)


def test_repairs_do_not_change_the_bundle_they_are_tried_on():
    b = parse(firm(**LOCKED_OUT))
    was = dump(b)
    for fix in ("admit_service:WS-1", "permission_sync", "hold:WS-1", "expand_groups", "wall_interval"):
        apply(b, fix)
    assert dump(b) == was


def test_sync_time():
    # 1,800,000 documents / 100 a page = 18,000 requests / 120 a minute = 150 minutes.
    assert sync_hours(parse(firm())) == (2.5, 4)
    assert sync_hours(parse(firm(connector=[('_hours": 4', '_hours": 1')]))) == (2.5, 2.5)
