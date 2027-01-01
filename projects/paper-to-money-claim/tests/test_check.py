from claimtrace.check import verify
from claimtrace.pages import Page, Word


def page(*lines, conf=96.0):
    words = []
    for number, line in enumerate(lines):
        for index, text in enumerate(line.split()):
            box = (index * 0.1, number * 0.05, index * 0.1 + 0.09, number * 0.05 + 0.03)
            words.append(Word(text, conf, box, number))
    return Page(words, b"", "test")


def one(pages, field="keys_returned", value="2026-09-01", page_number=1, quote="Keys returned: September 1, 2026"):
    answer = {"facts": [{"field": field, "value": value, "page": page_number, "quote": quote}]}
    return verify("deposit", answer, pages)[field]


def test_a_quote_on_its_page_is_accepted_with_page_and_box():
    fact = one([page("Notice", "Keys returned: September 1, 2026")])
    assert (fact.state, fact.value, fact.page) == ("read", "2026-09-01", 1)
    assert fact.box[1] == 0.05 and fact.box[2] > 0.4


def test_a_quote_that_is_not_there_is_rejected():
    fact = one([page("Keys returned: September 2, 2026")])
    assert (fact.state, fact.value) == ("open", None)
    assert "not on that page" in fact.why


def test_the_value_must_be_the_one_in_the_quote():
    fact = one([page("Keys returned: September 1, 2026")], value="2026-09-11")
    assert fact.state == "open" and "not in the quoted text" in fact.why


def test_a_badly_read_word_is_not_used():
    fact = one([page("Keys returned: September 1, 2026", conf=40.0)])
    assert (fact.state, fact.value) == ("open", None)
    assert "unsure" in fact.why


def test_an_unreadable_value_keeps_its_line_for_the_cut_out():
    fact = one([page("Notice", "Keys returned#Qep 2026.")], value=None, quote="Keys returned#Qep 2026.")
    assert fact.state == "open" and fact.page == 1 and fact.box[1] == 0.05


def test_two_identical_lines_become_two_places_and_a_double_charge():
    line = "05/29/2026 BRIGHTWAY FITNESS 86.40"
    pages = [page(line, "05/30/2026 CORNER 12.75", line)]
    answer = {"facts": [{"field": f, "value": "86.40", "page": 1, "quote": line}
                        for f in ("charge_first", "charge_second")]}
    facts = verify("card", answer, pages)
    assert facts["charge_first"].box != facts["charge_second"].box
    assert facts["same_purchase"].value == "yes"


def test_one_line_quoted_twice_is_not_a_double_charge():
    line = "05/29/2026 BRIGHTWAY FITNESS 86.40"
    answer = {"facts": [{"field": f, "value": "86.40", "page": 1, "quote": line}
                        for f in ("charge_first", "charge_second")]}
    facts = verify("card", answer, [page(line)])
    assert facts["charge_second"].state == "open" and facts["same_purchase"].value is None


def test_a_missing_or_broken_answer_leaves_every_fact_open():
    for answer in ({}, {"facts": "no"}, {"facts": [1, {"field": "nonsense"}]}):
        assert all(f.state == "open" for f in verify("deposit", answer, [page("x")]).values())


def test_words_read_differently_are_rejected_but_keep_the_nearest_line_to_look_at():
    fact = one([page("Notice of move-out", "Keys returnedeSepre")], value=None, quote="Keys returned#Qep 2026.")
    assert (fact.state, fact.page) == ("open", 1)
    assert fact.box[1] == 0.05
