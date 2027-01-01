from speedcheck.questions import BY_ID, QUESTIONS
from speedcheck.scoring import check


def test_forty_prepared_questions():
    assert len(QUESTIONS) == 40 and len(BY_ID) == 40


def test_right_answer_needs_the_figure_and_the_reason():
    good = "Industrial valves lost the most, $33.5 million, because of a fire at the Corby Ridge plant."
    assert check(BY_ID["q1"], good).right
    assert not check(BY_ID["q1"], "Industrial valves lost the most, $33.5 million.").right
    assert not check(BY_ID["q1"], "Industrial valves fell because of a fire.").right


def test_a_figure_that_is_not_in_the_filing_makes_the_answer_wrong():
    result = check(BY_ID["q2"], "Total revenue was $801.4 million, up from $750.0 million.")
    assert not result.right
    assert result.invented == ["750.0"]


def test_rounded_and_worked_out_figures_are_accepted():
    assert check(BY_ID["q3"], "Service revenue grew about 24% from 98.4 to 121.7.").right
    assert check(BY_ID["q12"], "Debt less cash was 157.8 million at the end of 2025.").right


def test_years_and_dates_are_not_figures():
    assert check(BY_ID["q24"], "The agreement ends in June 2027.").invented == []


def test_every_figure_is_marked_for_the_page():
    result = check(BY_ID["q2"], "Revenue was 801.4 and profit 999.")
    assert [(mark["text"], mark["found"]) for mark in result.figures] == [("801.4", True), ("999", False)]


def test_cost_of_sales_is_one_step_from_the_filing():
    assert check(BY_ID["q13"], "Steel castings: cost of sales rose from 504.6 to 532.9.").invented == []


def test_a_share_named_in_a_note_counts_as_traced():
    assert check(BY_ID["q11"], "One city water programme is about a fifth, roughly 90.").invented == []


def test_an_answer_that_cannot_confirm_the_figure_is_not_right():
    assert not check(BY_ID["q39"], "Net income cannot be confirmed: 61.3 or 49.8.").right
