from made import cases

from stepcheck.rules import fit


def test_two_conditions_are_learned_and_printed():
    rows = cases(lambda r, i, n: "sealed" if r["value_usd"] > 5000 and r["category"] == "vehicle"
                 else "pallet" if r["value_usd"] < 200 else "auction", options=("sealed", "pallet", "auction"))
    rule = fit(rows[:400])
    assert all(rule.predict(r) == r["decision"] for r in rows[400:])
    assert len(rule.lines()) <= 6
    assert "Value over 5,000 dollars and category is vehicle: sealed." in rule.lines()


def test_six_lines_at_most_even_for_noise():
    rows = cases(lambda r, i, n: n)
    assert len(fit(rows[:400]).lines()) <= 6


def test_a_few_slips_do_not_grow_extra_lines():
    rows = cases(lambda r, i, n: "yes" if r["value_usd"] > 2000 else "no", slips=0.01)
    assert len(fit(rows[:400]).lines()) == 2
