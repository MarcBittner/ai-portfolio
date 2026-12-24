"""The plan against small cases that can be checked by hand."""
import itertools

import pytest

from itemdesk import form
from itemdesk.items import InputError, Item, Report, check, enemies, parse, terms_of
from itemdesk.main import SAMPLE, SETS

M = form.DEFAULT_MINUTES


def rep(name, domain, level, state):
    return Report(Item(name, domain, level, "s", ("a", "b", "c", "d"), "A"), [], None, [], level, state)


def plan(reports, need, pairs=(), least=None, hours=10, out=()):
    return form.plan(reports, list(pairs), need, least or {}, M, hours, set(out))


def test_the_cheapest_item_wins_and_a_gap_costs_a_new_item():
    pool = [rep("1", "A", "Apply", "rewrite"), rep("2", "A", "Apply", "edit"), rep("3", "B", "Apply", "clean")]
    p = plan(pool, {"A": 1, "B": 2})
    assert p["minutes"] == 15 + 90 and p["ready"] == 1 and p["new"] == 1 and p["picked"] == ["2", "3"]


def test_two_items_that_answer_each_other_never_meet():
    pool = [rep("1", "A", "Apply", "clean"), rep("2", "A", "Apply", "clean"), rep("3", "A", "Apply", "rewrite")]
    p = plan(pool, {"A": 2}, [{"a": "1", "b": "2"}])
    assert p["minutes"] == 45 and p["picked"] == ["1", "3"]


def test_a_level_can_make_a_dearer_item_the_right_one():
    pool = [rep("1", "A", "Remember", "clean"), rep("2", "A", "Analyze", "edit")]
    assert plan(pool, {"A": 1})["minutes"] == 0
    assert plan(pool, {"A": 1}, least={"Analyze": 1})["picked"] == ["2"]


def test_the_work_is_quickest_first_and_shows_where_the_time_runs_out():
    pool = [rep("1", "A", "Apply", "rewrite"), rep("2", "A", "Apply", "rekey"), rep("3", "A", "Apply", "edit")]
    p = plan(pool, {"A": 3}, hours=0.5)
    assert [(w["id"], w["by"], w["fits"]) for w in p["work"]] == [("2", 5, True), ("3", 20, True), ("1", 65, False)]
    assert not p["reachable"] and p["short"] == ["1 (A, Apply)"]


def test_an_item_left_out_is_replaced():
    pool = [rep("1", "A", "Apply", "clean"), rep("2", "A", "Apply", "edit")]
    assert plan(pool, {"A": 1}, out=["1"])["picked"] == ["2"]


def test_a_blueprint_that_cannot_be_met_is_refused():
    with pytest.raises(InputError, match="levels alone need 3"):
        plan([], {"A": 2}, least={"Apply": 3})
    with pytest.raises(InputError, match="no items"):
        plan([], {"A": 0})


def sample(name="green-belt"):
    s = SETS[name]
    b = parse((SAMPLE / s["file"]).read_text())
    return [check(i, terms_of(s["terms"])) for i in b], enemies(b), s


def test_the_sample_form():
    reports, pairs, s = sample()
    p = form.plan(reports, pairs, s["need"], s["least"], M, s["hours"], set())
    # Six short jobs of 5 minutes, three edits of 15 and one rewrite of 45.
    assert (p["size"], p["ready"], p["minutes"], p["reachable"]) == (17, 7, 6 * 5 + 3 * 15 + 45, False)
    assert p["short"] == ["GB-19 (Control, Understand)"] and not {"GB-20", "GB-21"} <= set(p["picked"])


def test_the_devops_plan_is_the_best_of_all_choices():
    """Every way to pick seven of the eight items, priced one by one."""
    reports, _, s = sample("devops")
    best = min(sum(M[r.state] for r in c) for c in itertools.combinations(reports, 7)
               if all(sum(r.item.domain == d for r in c) == n for d, n in s["need"].items())
               and sum(r.counts_as == "Apply" for r in c) >= 3)
    assert form.plan(reports, [], s["need"], s["least"], M, 1, set())["minutes"] == best == 80
