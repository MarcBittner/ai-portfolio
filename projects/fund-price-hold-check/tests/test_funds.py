from decimal import Decimal as D

from pricecheck import engine, funds


def result(key):
    return engine.analyse(funds.month(key), funds.answer(key))


def test_every_prepared_fund_has_five_to_eight_differences():
    for key in funds.KEYS:
        assert 5 <= len(result(key).differences) <= 8, key


def test_the_first_fund_asks_about_the_one_payment():
    r = result("heronsgate")
    asked = [d for d in r.differences if d.status == "asked"]
    assert len(asked) == 1 and r.differences[0] is asked[0]
    v = engine.judge(r, {})
    assert v.hold
    assert "$24.32" in v.sentence and "$24.29" in v.sentence
    assert engine.cents(asked[0].candidates[1].effect) == D("-2.50")


def test_the_late_trade_holds_the_second_fund_and_the_third_may_go():
    assert engine.judge(result("quillbrook"), {}).hold
    assert not engine.judge(result("tamarack"), {}).hold
