from datetime import date

import pytest
from helpers import agreement, portfolio, work

from aiquarter.models import Reply, Table
from aiquarter.rules import findings, wait_weeks


def level(p, rule, agreement_id=None):
    return [f.level for f in findings(p.works[0], p)
            if f.rule == rule and (agreement_id is None or f.agreement == agreement_id)]


def test_terms_follow_the_data_through_every_table_built_from_it():
    p = portfolio([work("w", 1, tables=("gold",), method="train")],
                  agreements=[agreement("open"), agreement("state", train="no")],
                  tables=[Table(id="raw", name="Raw claims", agreements=["state"]),
                          Table(id="silver", name="Clean claims", tables=["raw"], agreements=["open"]),
                          Table(id="gold", name="Member view", tables=["silver"])])
    stop = [f for f in findings(p.works[0], p) if f.level == "stop"]
    assert [(f.rule, f.agreement) for f in stop] == [("train", "state")]
    assert stop[0].path == ["Member view", "Clean claims", "Raw claims"]


@pytest.mark.parametrize("answer,expected", [("yes", []), ("ask", ["wait"]), ("silent", ["wait"]), ("no", ["stop"])])
def test_training_answer_decides_the_level(answer, expected):
    p = portfolio([work("w", 1, method="train")], agreements=[agreement(train=answer)])
    assert level(p, "train") == expected
    p = portfolio([work("w", 1, method="prompt")], agreements=[agreement(train=answer)])
    assert level(p, "train") == []


def test_a_purpose_outside_the_agreement_is_a_stop():
    p = portfolio([work("w", 1, purpose="payment_integrity")])
    assert level(p, "purpose") == ["stop"]


def test_vendor_abroad_needs_both_clauses():
    p = portfolio([work("w", 1, host="vendor_abroad")], agreements=[agreement(outside="ask", abroad="no")])
    assert level(p, "outside") == ["wait"] and level(p, "abroad") == ["stop"]
    p = portfolio([work("w", 1, host="vendor_us")], agreements=[agreement(outside="ask", abroad="no")])
    assert level(p, "abroad") == []


def test_linking_counts_only_person_level_sources():
    tables = [Table(id="t", name="T", agreements=["a", "b"])]
    two = [agreement("a", link="no"), agreement("b")]
    assert level(portfolio([work("w", 1)], agreements=two, tables=tables), "link") == ["stop"]
    two = [agreement("a", link="no"), agreement("b", person_level=False)]
    assert level(portfolio([work("w", 1)], agreements=two, tables=tables), "link") == []


def test_small_cells():
    assert level(portfolio([work("w", 1, smallest_cell=10)]), "cell") == ["stop"]
    assert level(portfolio([work("w", 1, smallest_cell=11)]), "cell") == []
    p = portfolio([work("w", 1, smallest_cell=5)], agreements=[agreement(smallest_cell=None)])
    assert level(p, "cell") == ["stop"]
    p = portfolio([work("w", 1, smallest_cell=5)], agreements=[agreement(smallest_cell=None, person_level=False)])
    assert level(p, "cell") == []


def test_agreement_that_ends_inside_the_quarter_holds_the_launch_not_the_build():
    # 13 weeks from Monday 2027-01-04 end on 2027-04-05.
    p = portfolio([work("w", 1)], agreements=[agreement(ends=date(2027, 4, 4), notice_days=60)])
    f = next(f for f in findings(p.works[0], p) if f.rule == "ends")
    assert (f.level, f.holds, f.weeks) == ("wait", "live", 9)
    assert level(portfolio([work("w", 1)], agreements=[agreement(ends=date(2027, 4, 5))]), "ends") == []
    assert level(portfolio([work("w", 1)], agreements=[agreement(ends=date(2027, 1, 3))]), "ends") == ["stop"]


def test_replies_from_the_data_owner():
    ask = [agreement(outside="ask")]
    w = work("w", 1, host="vendor_us")
    for answer, expected in (("granted", []), ("refused", ["stop"])):
        reply = Reply(work="w", agreement="open", rule="outside", answer=answer)
        assert level(portfolio([w], agreements=ask, replies=[reply]), "outside") == expected
    # A yes cannot overrule a clause that forbids the use outright.
    reply = Reply(work="w", agreement="open", rule="outside", answer="granted")
    assert level(portfolio([w], agreements=[agreement(outside="no")], replies=[reply]), "outside") == ["stop"]


def test_notice_rounds_up_to_whole_weeks():
    assert [wait_weeks(agreement(notice_days=n)) for n in (0, 7, 8, 30, 45, None)] == [0, 1, 2, 5, 7, 5]


def test_human_review():
    p = portfolio([work("w", 1, human_review=False)], agreements=[agreement(human_review=True)])
    assert level(p, "review") == ["stop"]
