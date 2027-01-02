"""The traps, with their right answers, written before the checker."""

from breadrows.proof import prove

DAY = "2026-10-08"
PRICES = {"Farm White": 360, "Dark Rye": 420, "Honey Spelt": 540, "Seed Crown": 480, "Seed Tin": 480}
CLEAN = [("Farm White", 10, 360), ("Dark Rye", 8, 420)]


def rec(bread, qty, hour="09", cents=None):
    price = PRICES[bread] if cents is None else cents
    return {"hour": hour, "bread": bread, "qty": qty, "price": f"{price / 100:.2f}",
            "amount": f"{qty * price / 100:.2f}"}


def closing(*extra):
    rows = CLEAN + [(r["bread"], r["qty"], PRICES[r["bread"]]) for r in extra]
    return len(rows), sum(r[1] for r in rows), sum(r[1] * r[2] for r in rows)


def run(held, readings, total, clean_texts=()):
    return prove(DAY, PRICES, CLEAN, held, total, readings, clean_texts)


def line(bread="Dark Rye", qty="5", price="4.20", amount="21.00", day=DAY, hour="09"):
    return f"{day};{hour};{bread};{qty};{price};{amount}"


def test_swapped_quantity_and_price_is_proven():
    r = rec("Dark Rye", 5)
    assert run([line(qty="4.20", price="5")], [[r]], closing(r)).proven


def test_comma_and_missing_quantity_and_wrong_date_are_proven():
    r = rec("Dark Rye", 5)
    for text in (line(price="4,20", amount="21,00"), line(qty=""), line(day="2026-08-10")):
        assert run([text], [[r]], closing(r)).proven, text


def test_two_lines_run_into_one_are_proven():
    a, b = rec("Dark Rye", 5), rec("Honey Spelt", 3)
    text = line() + line("Honey Spelt", "3", "5.40", "16.20")
    assert run([text], [[a, b]], closing(a, b)).proven


def test_lost_minus_sign_only_the_return_is_proven():
    back = rec("Dark Rye", -2)
    text = line(qty="2", amount="8.40") + ";RET"
    assert run([text], [[back]], closing(back)).proven
    assert not run([text], [[rec("Dark Rye", 2)]], closing(back)).proven


def test_line_sent_twice_the_line_count_shows_it():
    text = line("Farm White", "10", "3.60", "36.00")
    assert run([text], [[]], closing(), [text]).proven
    assert not run([text], [[rec("Farm White", 10)]], closing(), [text]).proven


def test_hand_typed_note_is_proven():
    a, b = rec("Dark Rye", 2, "09"), rec("Farm White", 1, "09")
    assert run(["2 rye, 1 wht, card"], [[a, b]], closing(a, b)).proven


def test_two_breads_at_one_price_stay_open():
    r = rec("Seed Tin", 5)
    got = run([line("Seed", "5", "4.80", "24.00")], [[r]], closing(r))
    assert not got.proven
    assert "Seed Crown" in got.reason and "Seed Tin" in got.reason


def test_two_faults_cancelling_in_loaves_are_caught_by_the_money():
    right = [rec("Dark Rye", 5), rec("Farm White", 7)]
    wrong = [[rec("Dark Rye", 6)], [rec("Farm White", 6)]]
    held = [line(qty=""), line("Farm White", "", "3.60", "25.20")]
    got = run(held, wrong, closing(*right))
    assert not got.proven
    assert sum(w[0]["qty"] for w in wrong) == sum(r["qty"] for r in right)


def test_unreadable_closing_total_proves_nothing():
    got = run([line(qty="")], [[rec("Dark Rye", 5)]], None)
    assert not got.proven and "closing total" in got.reason


def test_cannot_read_is_never_used():
    assert not run([line(qty="")], [None], closing(rec("Dark Rye", 5))).proven


def test_wrong_price_or_amount_is_rejected():
    r = rec("Dark Rye", 5)
    bad = dict(r, amount="20.00")
    assert not run([line(qty="")], [[bad]], closing(r)).proven
    assert not run([line(qty="")], [[rec("Dark Rye", 5, cents=400)]], closing(r)).proven


def test_too_many_possible_readings_proves_nothing():
    held = ["?;?;?;?;?;?", "?;?;?;?;?;??", "?;?;?;?;?;???"]
    got = run(held, [[rec("Dark Rye", 5)]] * 3, (5, 40, 17000))
    assert not got.proven and "too many" in got.reason
