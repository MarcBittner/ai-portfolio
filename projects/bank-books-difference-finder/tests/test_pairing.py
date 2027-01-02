from helpers import pairs, run

from bankbooks import engine

# Two checks of one amount, two days apart; only 2038 was cashed.
TWINS_BANK = [(30, 2038, -125_000)]
TWINS_BOOKS = [(26, "check", 2038, "Fernhill Dairy", -125_000), (28, "check", 2041, "Alder Roofing", -125_000)]


def causes(result):
    return [(line["cause"], line["check_no"]) for line in result["lines"]]


def test_nearest_day_names_the_wrong_twin_with_a_total_right_to_the_cent():
    result = run(TWINS_BANK, TWINS_BOOKS, rule=2)
    assert pairs(result) == {(1, 2)}
    assert causes(result) == [("not_cashed", "2038")]
    assert result["difference"] == 125_000 and result["unexplained"] == 0


def test_check_number_names_the_right_twin():
    result = run(TWINS_BANK, TWINS_BOOKS, rule=3)
    assert pairs(result) == {(1, 1)}
    assert causes(result) == [("not_cashed", "2041")]
    assert result["difference"] == 125_000


def test_two_and_two_never_become_four():
    bank = [(5, None, -5_000), (5, None, -5_000)]
    books = [(5, "debit", None, "A", -5_000), (5, "debit", None, "B", -5_000)]
    for rule in (1, 2, 3, 4):
        result = run(bank, books, rule=rule)
        assert len(result["pairs"]) == 2
        assert len({p["bank_line"] for p in result["pairs"]}) == 2
        assert len({p["entry_id"] for p in result["pairs"]}) == 2


def test_equal_claim_to_one_line_is_left_to_a_person():
    bank = [(16, None, -32_000)]
    books = [(14, "debit", None, "Birch Linen", -32_000), (14, "debit", None, "Cedar Farm", -32_000)]
    for rule in (2, 3, 4):
        result = run(bank, books, rule=rule)
        assert result["pairs"] == []
        assert [line["cause"] for line in result["lines"]] == ["choose"]
        assert "Birch Linen" in result["lines"][0]["text"] and "Cedar Farm" in result["lines"][0]["text"]
        assert result["difference"] == 32_000 and result["unexplained"] == 0


def test_the_order_of_rows_never_decides():
    bank = [(6, None, -700), (9, None, -700), (12, None, -900)]
    books = [(5, "debit", None, "A", -700), (8, "debit", None, "B", -700), (11, "debit", None, "C", -900)]
    for rule in (2, 4):
        first = run(bank, books, rule=rule)
        second = run(bank[::-1], books[::-1], rule=rule)
        named = [{p["party"] for p in r["pairs"]} for r in (first, second)]
        assert named[0] == named[1]
        assert first["difference"] == second["difference"]


CARD_BOOKS = [(3, "card", None, f"Card sale, till {i}", cents) for i, cents in enumerate((1_100, 2_200, 3_300), 1)]


def test_a_days_card_sales_add_up_to_one_line():
    bank = [(4, None, 6_600, "CARD SALES DEPOSIT")]
    under_three = run(bank, CARD_BOOKS, rule=3)
    assert under_three["pairs"] == []
    assert [line["cause"] for line in under_three["lines"]] == ["cards_open"]
    assert under_three["difference"] == 0
    under_four = run(bank, CARD_BOOKS, rule=4)
    assert pairs(under_four) == {(1, 1), (1, 2), (1, 3)}
    assert under_four["lines"] == []


def test_swapped_digits_are_named():
    bank = [(20, 2019, -198_000)]
    books = [(16, "check", 2019, "Alder Roofing", -189_000)]
    for rule in (1, 2, 3, 4):
        result = run(bank, books, rule=rule)
        assert causes(result) == [("wrong_amount", "2019")]
        assert "Two digits are swapped" in result["lines"][0]["todo"]
        assert result["difference"] == -9_000 and result["unexplained"] == 0


def test_not_entered_and_not_explained():
    bank = [(31, None, -4_500, "MONTHLY SERVICE FEE"), (8, 2001, -700), (14, 2001, -700)]
    books = [(6, "check", 2001, "A", -700)]
    result = run(bank, books, rule=4)
    assert sorted(causes(result)) == [("not_entered", ""), ("not_explained", "2001")]
    assert result["unexplained"] == -700
    assert result["difference"] == -5_200 == sum(line["effect"] for line in result["lines"])


def test_every_step_agrees_with_itself_on_december():
    for rule in (1, 2, 3, 4):
        result = engine.run("2026-12", repaired=True, rule=rule)
        bank_ids = {p["bank_line"] for p in result["pairs"]}
        entry_ids = [p["entry_id"] for p in result["pairs"]]
        assert len(entry_ids) == len(set(entry_ids))
        assert len(bank_ids) <= result["counts"]["bank_lines"]
        tie = result["tie"]
        assert tie["bank"] - tie["not_cashed"] == tie["books"] + tie["corrections"] + tie["unexplained"]
        assert sum(line["effect"] for line in result["lines"]) == result["difference"]
        pair_step = next(s for s in result["steps"] if s["name"] == "Pair")
        assert pair_step["sum_in"] == pair_step["sum_out"]


def test_rule_four_pairs_nothing_wrong_in_december():
    assert engine.run("2026-12", repaired=True, rule=2)["counts"]["wrong"] > 0
    assert engine.run("2026-12", repaired=True, rule=4)["counts"]["wrong"] == 0
