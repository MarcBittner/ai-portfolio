"""The guided path and its evidence rules. Counts below were checked by reading the orders."""
import re

import pytest

from stepbench import desk, replay
from stepbench.client import ORDER, ORDERS
from stepbench.plan import Counts, Money, Route, StepMoney

HABIT = {"kind": "item", "customer": "C-1001", "written": "BV-15", "enter": "IV-15"}
FOR_ALL = HABIT | {"customer": None}
MONTH_FIRST = {"kind": "date", "customer": "C-1013", "written": None, "enter": "month_first"}
MONEY = Money(**desk.DEFAULT_MONEY)
STEPS = {k: StepMoney(**v) for k, v in desk.DEFAULT_STEPS.items()}


def plan(rules=(), opened=()):
    p = desk.plan(list(rules), list(opened), MONEY, STEPS)
    return p, {s["id"]: s for s in p["steps"]}


def test_the_habit_is_in_no_mail_and_both_routes_miss_it():
    # Counted from the raw orders, not through the readers.
    ids = [o["id"] for o in ORDERS if o["batch"] == 0 and o["desk"]["customer"] == "C-1001"
           and re.search(r"BV[- ]?15", o["body"])]
    p, _ = plan()
    found = p["repeated"][0]
    assert sorted(found["orders"]) == sorted(ids) and len(ids) == 11
    assert found["model_too"] == 11
    assert all("IV-15" not in ORDER[i]["body"] for i in ids)


def test_rule_for_everybody_breaks_customers_who_mean_the_ball_valve():
    t = desk.try_rule([], FOR_ALL, [], MONEY, STEPS)
    assert len(t["changes"]["fixed"]) == 11 and len(t["changes"]["broken"]) == 3
    assert all(r["customer"] != "Brightwater Heating" for r in t["changes"]["broken"])


def test_rule_for_that_customer_fixes_and_breaks_nothing():
    t = desk.try_rule([], HABIT, [], MONEY, STEPS)
    assert len(t["changes"]["fixed"]) == 11 and not t["changes"]["broken"]
    assert t["month_after"] < t["month_before"]


def test_item_leaves_the_clerk_once_the_habit_is_known():
    assert plan()[1]["item"]["shape"] == "hand"
    after = plan([HABIT])[1]["item"]
    assert after["shape"] == "model" and after["model_mode"] == "confirm"


def test_a_month_opened_before_a_rule_was_written_proves_nothing():
    november = {"month": 1, "rules": [HABIT]}
    assert replay.months([HABIT], [november]) == ([1], [0, 1])
    assert replay.months([HABIT, MONTH_FIRST], [november]) == ([], [0, 1])
    # Taking the new rule out again restores the earlier proof: the rules are the ones fixed before opening.
    assert replay.months([HABIT], [november])[0] == [1]


def test_november_takes_dates_off_automatic_and_december_gives_them_back():
    october = plan([HABIT])[1]["date"]
    assert (october["shape"], october["rule_mode"]) == ("rule", "alone")
    opened = [{"month": 1, "rules": [HABIT]}]
    p, steps = plan([HABIT], opened)
    assert p["proven"] and p["basis"] == ["November"]
    assert steps["date"]["rule_mode"] == "confirm" and steps["date"]["rule"]["wrong"] == 3
    assert [c["step"] for c in p["changed"]] == ["date"]
    assert p["repeated"][0]["kind"] == "date" and p["repeated"][0]["customer"] == "C-1013"
    rules = [HABIT, MONTH_FIRST]
    assert not plan(rules, opened)[0]["proven"]
    p, steps = plan(rules, opened + [{"month": 2, "rules": rules}])
    assert p["proven"] and p["basis"] == ["December"]
    assert steps["date"]["rule_mode"] == "alone" and steps["date"]["rule"]["wrong"] == 0


def test_december_takes_the_order_number_off_automatic():
    """Two mails name only the replaced number after an order label; the plain rule enters it."""
    rules = [HABIT, MONTH_FIRST]
    opened = [{"month": 1, "rules": [HABIT]}, {"month": 2, "rules": rules}]
    po = plan(rules, opened)[1]["po"]
    assert po["rule"]["wrong"] == 2 and po["rule_mode"] == "confirm"


def test_a_check_does_not_shop_for_a_new_winner():
    counts = Counts(120, Route(110, 2), Route(8, 0), Route(120, 0))
    free = desk.price_step("customer", counts, STEPS["customer"], MONEY)
    held = desk.price_step("customer", counts, STEPS["customer"], MONEY, proposed="rule")
    assert free["shape"] == "model" and held["shape"] == "rule"
    assert any("reason to propose it" in w for w in held["why"])


def test_a_check_can_send_a_step_back_to_the_clerk():
    counts = Counts(120, Route(110, 30), Route(8, 0), Route(120, 0))
    assert desk.price_step("customer", counts, STEPS["customer"], MONEY, proposed="rule")["shape"] == "hand"


def test_dearer_mistake_changes_the_advice():
    dear = STEPS | {"date": StepMoney(**(desk.DEFAULT_STEPS["date"] | {"mistake": 400}))}
    p = desk.plan([HABIT], [], MONEY, dear)
    assert next(s for s in p["steps"] if s["id"] == "date")["rule_mode"] != "alone"


def test_few_orders_a_month_sends_every_step_to_the_clerk():
    few = Money(**(desk.DEFAULT_MONEY | {"volume": 20}))
    assert {s["shape"] for s in desk.plan([HABIT], [], few, STEPS)["steps"]} == {"hand"}


def test_rule_order_does_not_matter_and_the_later_duplicate_wins():
    assert replay.canonical([HABIT, MONTH_FIRST]) == replay.canonical([MONTH_FIRST, HABIT])
    assert replay.canonical([HABIT, HABIT | {"enter": "ask"}]) == [HABIT | {"enter": "ask"}]


@pytest.mark.parametrize("step", ["customer", "po", "item", "quantity", "date"])
def test_counts_add_up(step):
    c = replay.counts(step, [], [0])
    rows = desk.order_rows(step, [], [])
    assert c.n == len(rows) == 120
    assert c.rule.answered == sum(r["rule_grade"] != "handed" for r in rows)
    assert c.rule.wrong == sum(r["rule"] != "" and r["rule"] != r["desk"] for r in rows)


def test_client_sheet_says_checked_not_proven():
    """120 orders without a mistake are no proof, so the page for the client may not say so."""
    assert plan()[0]["sheet"].splitlines()[2].startswith("Draft only.")
    sheet = plan([HABIT], [{"month": 1, "rules": [HABIT]}])[0]["sheet"]
    assert "Checked on 120 orders from November" in sheet and "roven" not in sheet
