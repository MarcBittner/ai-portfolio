from rolloutdesk.plan import COSTS, best, one_more, options

ON, SILENT, HOLD = "on", "silent", "hold"


def outcome(table):
    """A replay table: fab -> {work: decision}. Work a fab does not list changes nothing there."""
    def replay(fab, work):
        known = set().union(*table[fab])
        return table[fab].get(frozenset(work) & known, HOLD)
    return replay


def menu(table):
    return {fab: options(fab, ["window", "own", "raise", "keep", "upgrade"], outcome(table), COSTS) for fab in table}


TABLE = {
    "a": {frozenset(): ON},
    "b": {frozenset({"window"}): SILENT, frozenset({"window", "own"}): ON},
    "c": {frozenset({"window"}): ON},
    "d": {frozenset(): SILENT, frozenset({"own"}): ON},
    "e": {frozenset(): SILENT, frozenset({"keep"}): ON},
    "f": {frozenset({"upgrade"}): SILENT},
}


def test_shared_work_is_paid_once():
    plan = best(menu(TABLE), COSTS, 99, 99, set())
    # window 4+1, own twice 1+3, keep 3+0; the upgrade (6+0) still earns a silent run.
    assert (plan["eng"], plan["ds"]) == (4 + 1 + 1 + 3 + 6, 1 + 3 + 3)
    assert plan["on"] == ["a", "b", "c", "d", "e"]


def test_capacity_picks_the_most_fabs_and_a_promise_breaks_the_tie():
    # 8 and 4 days: window + one own baseline + keep = 8 and 4. b and d compete for the last three days.
    assert best(menu(TABLE), COSTS, 8, 4, set())["on"] == ["a", "b", "c", "e"]
    assert best(menu(TABLE), COSTS, 8, 4, {"d"})["on"] == ["a", "c", "d", "e"]


def test_a_promise_outranks_the_count():
    # 5 and 3 days: {c} + nothing, or {d, e}. Without a promise two beat one; with c promised, c wins.
    assert best(menu(TABLE), COSTS, 5, 3, set())["on"] == ["a", "d", "e"]
    assert best(menu(TABLE), COSTS, 5, 3, {"c"})["on"] == ["a", "c"]


def test_no_days_means_no_work():
    plan = best(menu(TABLE), COSTS, 0, 0, {"b"})
    assert plan["on"] == ["a"] and plan["work"] == []


def test_the_smallest_extra_capacity_that_opens_one_more():
    # All five need 9 and 7. From 8 and 4 that is one engineer day and three data scientist days.
    assert one_more(menu(TABLE), COSTS, 8, 4, set()) == {"eng": 1, "ds": 3, "fabs": ["d"]}
    assert one_more(menu(TABLE), COSTS, 9, 7, set()) is None


def test_days_can_be_halves():
    costs = {**COSTS, "keep": (2.5, 0)}
    assert best(menu(TABLE), costs, 2.5, 0, set())["on"] == ["a", "e"]


def test_a_fab_that_does_not_need_the_shared_fix_is_still_planned_beside_it():
    mixed = {fab: options(fab, ["window", "own", "keep"] if fab in "bc" else ["own", "keep"], outcome(TABLE), COSTS)
             for fab in TABLE}
    assert best(mixed, COSTS, 8, 4, {"d"})["on"] == ["a", "c", "d", "e"]
