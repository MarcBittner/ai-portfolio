import copy

import pytest

from buyercash import engine

USUAL = ("usual", "usual", "usual")
LATE = ("late", "late", "late")


@pytest.fixture()
def data():
    return copy.deepcopy(engine.load())


def all_runs(data):
    for kind in data.assumptions["kinds"]:
        for price in data.assumptions["prices"]:
            for case in engine.CASES:
                yield kind, price, case


def test_27_cases_and_432_runs(data):
    assert len(engine.CASES) == 27
    assert len(list(all_runs(data))) == 432


def test_second_way_agrees_in_all_runs(data):
    import second_way

    for kind, price, case in all_runs(data):
        run = engine.run(data, kind, price, case)
        cash = second_way.cash_by_month(data, kind, price, case)
        assert [m.cash for m in run.months] == cash, (kind, price, case)


def test_cash_in_less_cash_out_is_the_change_every_month(data):
    for kind, price, case in all_runs(data):
        before = data.assumptions["cash"]
        for month in engine.run(data, kind, price, case).months:
            assert month.cash - before == month.money_in - month.money_out
            before = month.cash


@pytest.mark.parametrize("mark", ["budget", "signer", "by", "result"])
def test_one_missing_mark_never_reaches_sales(data, mark):
    for interview in data.interviews:
        interview["marks"][mark] = False
    for kind in data.assumptions["kinds"]:
        assert engine.run(data, kind, 120000, USUAL).sales == 0


def test_higher_price_never_adds_a_buyer(data):
    for kind in data.assumptions["kinds"]:
        counts = [len(engine.buyers(data, kind, p)) for p in data.assumptions["prices"]]
        assert counts == sorted(counts, reverse=True)


def test_traps_in_the_notes(data):
    ids = {i for kind in data.assumptions["kinds"] for b in engine.buyers(data, kind, 240000) for i in b.ids}
    for trap in (5, 6, 7, 20, 30):  # fan, money ends early, "send a price", free only twice
        assert trap not in ids
    assert 8 not in ids  # signer limit below the price
    assert 8 in {i for b in engine.buyers(data, "range", 120000) for i in b.ids}
    offices = [b for b in engine.buyers(data, "range", 240000) if 1 in b.ids or 2 in b.ids]
    assert len(offices) == 1 and offices[0].ids == [1, 2]


def test_one_requirement_may_not_be_cut_to_stay_under_the_line():
    with pytest.raises(engine.SplitRefused, match="may not be cut"):
        engine.check_purchases(480000, [240000, 240000], 350000)
    engine.check_purchases(480000, [480000], 350000)
    engine.check_purchases(300000, [150000, 150000], 350000)


def test_over_the_line_takes_the_longer_way_for_ranges_only(data):
    assert engine.run(data, "range", 340000, USUAL).signed[0] == 6
    assert engine.run(data, "range", 480000, USUAL).signed[0] == 11
    cheap, dear = (engine.run(data, "contractor", price, USUAL) for price in (120000, 340000))
    assert dear.signed == cheap.signed[:1]


def test_stopgap_holds_a_new_government_trial_until_january(data):
    assert engine.run(data, "range", 240000, ("late", "usual", "usual")).signed[0] == 12  # January 2028, not October
    assert engine.run(data, "contractor", 240000, ("late", "usual", "usual")).signed[0] == 14


def test_never_more_than_two_trials_at_once(data):
    for kind, price, case in all_runs(data):
        run = engine.run(data, kind, price, case)
        for month in range(1, 37):
            assert sum(1 for s, e in run.trials if s <= month <= e) <= 2


@pytest.mark.parametrize("fact", ["office_prototype_competed", "office_prototype_finished_successfully"])
def test_follow_on_needs_both_facts(data, fact):
    with_both = engine.run(data, "office", 240000, USUAL)
    data.assumptions[fact] = False
    without = engine.run(data, "office", 240000, USUAL)
    assert without.sales == 240000 * len(without.trials) < with_both.sales


def test_none_yet_names_the_smallest_gap_and_month(data):
    data.assumptions["cash"] = 100000
    plan = engine.plan(data, 240000)
    assert plan.verdict == "none" and plan.choice is None
    assert plan.gap.dollars > 0 and 1 <= plan.gap.month <= 36
    data.assumptions["cash"] = 100000 + plan.gap.dollars
    assert engine.plan(data, 240000).verdict != "none"


def test_two_within_ten_percent_is_too_close(data):
    data.assumptions["cash"] = 100_000_000
    kinds = data.assumptions["kinds"]
    kinds["contractor"] = copy.deepcopy(kinds["range"])
    for interview in [i for i in data.interviews if i["kind"] == "contractor"]:
        data.interviews.remove(interview)
    for interview in [i for i in data.interviews if i["kind"] == "range"]:
        data.interviews.append(dict(copy.deepcopy(interview), kind="contractor", id=interview["id"] + 100))
    del kinds["office"]
    data.interviews[:] = [i for i in data.interviews if i["kind"] != "office"]
    plan = engine.plan(data, 240000)
    assert plan.verdict == "close" and len(plan.rivals) == 2
    assert plan.question.endswith("?")
