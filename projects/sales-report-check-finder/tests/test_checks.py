import pytest

from salescheck import data
from salescheck.checks import CHECKS, Shop


@pytest.fixture(scope="module")
def shop():
    return Shop()


def by_id(result):
    return {c["id"]: c for c in result["checks"]}


def test_limits_come_from_the_clean_months_only(shop):
    limits = shop.limits("price", shop.clean_days)
    assert max(hi for _, _, _, hi in limits) < 10_000  # pesos would push this far higher


def test_each_error_is_caught_by_its_own_check_and_the_total_becomes_right(shop):
    result = shop.run(None)
    checks = by_id(result)
    assert checks["repeat"]["caught"] == "A day loaded twice"
    assert checks["quiet"]["caught"] == "A store's sales stopped arriving"
    assert checks["price"]["caught"] == "Pesos counted as dollars"
    assert result["report"]["after_cents"] == result["report"]["true_cents"]
    assert result["report"]["before_cents"] != result["report"]["true_cents"]


def test_worth_of_the_errors_adds_up_to_the_wrong_amount(shop):
    report = shop.run(None)["report"]
    moved = sum(e["moved_cents"] for e in report["errors"])
    assert report["before_cents"] - report["true_cents"] == moved


@pytest.mark.parametrize("dropped", ["repeat", "quiet", "price"])
def test_a_dropped_check_leaves_its_error_in(shop, dropped):
    keep = [c.id for c in CHECKS if c.id != dropped and c.id != "takings"]
    report = shop.run(keep)["report"]
    left = [e for e in report["errors"] if not e["caught"]]
    assert len(left) == 1
    assert report["after_cents"] - report["true_cents"] == left[0]["moved_cents"]


def test_the_one_copy_limit_is_read_from_the_clean_days(shop):
    assert shop.limits("repeat", shop.clean_days) == [(1,)]
    assert shop.limits("repeat", ["2026-11-10"]) == [(2,)]


def test_holiday_sale_raises_no_alarm(shop):
    lines = by_id(shop.run(None))["lines"]
    assert lines["false_alarm_days"] == 0
    assert not set(lines["flagged_days"]) & {d.isoformat() for d in data.SALE_DAYS}
    assert lines["caught"] == ""


def test_the_useless_check_is_marked_dropped_and_repairs_nothing(shop):
    first = shop.run(None)
    takings = by_id(first)["takings"]
    assert takings["useless"] and not takings["kept"]
    assert takings["false_alarm_days"] > 5
    assert shop.run(["takings"])["report"]["after_cents"] == first["report"]["before_cents"]


def test_the_useful_checks_never_ring_on_clean_days(shop):
    for c in shop.run(None)["checks"]:
        if c["id"] != "takings":
            assert c["false_alarm_days"] == 0, c["id"]


def test_dropping_everything_and_running_again_recovers(shop):
    nothing = shop.run([])["report"]
    assert nothing["after_cents"] == nothing["before_cents"]
    assert shop.run(None)["report"]["after_cents"] == nothing["true_cents"]
