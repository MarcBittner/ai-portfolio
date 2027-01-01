import pytest

from pretax_bench import rules

PASSAGES = {
    "supp": {"id": "supp", "text": "Supplements count only when they treat a diagnosed condition. Otherwise they do not.", "kinds": ["supplement"]},
    "gen": {"id": "gen", "text": "Medical care expenses must be primarily to alleviate or prevent an illness.", "kinds": ["all"]},
    "dent": {"id": "dent", "text": "You can include the amounts you pay for dental treatment.", "kinds": ["care"]},
}
GIVEN = ["supp", "gen", "dent"]
PRODUCT = {"id": "g01", "department": "supplement"}
GOOD = {"place": "condition", "passage": "supp", "sentence": "Supplements count only when they treat a diagnosed condition."}


def answer(**change):
    return {**GOOD, **change}


def test_a_quoted_sentence_must_be_word_for_word():
    assert rules.quote_found(GOOD, GIVEN, PASSAGES)
    assert not rules.quote_found(answer(sentence="Supplements count only if they treat a condition."), GIVEN, PASSAGES)


def test_spacing_and_curly_quotes_do_not_break_the_match():
    passages = {"q": {"id": "q", "text": "You can’t include the “wellness” items here at all.", "kinds": ["all"]}}
    assert rules.quote_found({"passage": "q", "sentence": "You can't  include the \"wellness\" items here at all."}, ["q"], passages)


def test_a_sentence_from_a_passage_that_was_not_given_does_not_count():
    assert not rules.quote_found(GOOD, ["gen", "dent"], PASSAGES)


def test_one_word_is_not_a_quote():
    assert not rules.quote_found(answer(sentence="Supplements"), GIVEN, PASSAGES)


def test_no_passage_no_verdict():
    invented = answer(place="yes", sentence="All supplements may be bought with these accounts.")
    assert rules.verdict(invented, GIVEN, PASSAGES) == "person"
    assert rules.verdict(GOOD, GIVEN, PASSAGES) == "condition"


def test_code_sends_on_a_quote_that_is_not_there():
    bad = answer(sentence="All supplements may be bought with these accounts.")
    assert rules.send_on(bad, GOOD, PRODUCT, GIVEN, PASSAGES) == ["quote"]


def test_code_sends_on_a_passage_about_another_kind_of_product():
    other = answer(passage="dent", place="yes", sentence="You can include the amounts you pay for dental treatment.")
    assert rules.send_on(other, other, PRODUCT, GIVEN, PASSAGES) == ["kind"]


def test_code_sends_on_when_the_two_prompts_disagree():
    assert rules.send_on(GOOD, answer(place="no"), PRODUCT, GIVEN, PASSAGES) == ["disagree"]


def test_a_sound_answer_is_not_sent_on_however_unsure_it_says_it_is():
    assert rules.send_on(answer(confidence=0.01), GOOD, PRODUCT, GIVEN, PASSAGES) == []


def test_two_person_answers_need_no_quote():
    nobody = {"place": "person", "passage": "", "sentence": ""}
    assert rules.send_on(nobody, nobody, PRODUCT, GIVEN, PASSAGES) == []


@pytest.mark.parametrize("raw", ["", "I think yes", '{"place": "maybe"}', '["yes"]', "{broken"])
def test_an_unreadable_reply_goes_to_a_person(raw):
    got = rules.parse(raw)
    assert got["place"] == "person" and got["unreadable"]


def test_json_inside_a_code_fence_is_read():
    got = rules.parse('```json\n{"place": "no", "passage": "gen", "sentence": "x"}\n```')
    assert got["place"] == "no" and not got["unreadable"]


def test_search_finds_the_passage_that_shares_the_words():
    assert rules.Search(list(PASSAGES.values())).top("dental treatment for teeth", 1) == ["dent"]


def test_exact_test_on_the_products_where_two_ways_differ():
    assert rules.exact_p(0, 0) == 1.0
    assert rules.exact_p(5, 0) == pytest.approx(0.0625)
    assert rules.exact_p(6, 0) == pytest.approx(0.03125)
    assert rules.exact_p(3, 3) == 1.0


def test_cost_is_tokens_times_list_price():
    price = {"input": 2.0, "output": 10.0}
    assert rules.dollars(1_000_000, 100_000, price) == pytest.approx(3.0)


def test_a_passage_id_repeated_with_its_brackets_is_the_same_passage():
    assert rules.parse('{"place": "no", "passage": "[gen]", "sentence": "x"}')["passage"] == "gen"
