import functools
import inspect
import operator

import pytest

from instrcheck import corpus, draws, reader, wordings


@pytest.fixture(scope="module")
def data():
    return corpus.load()


def test_reader_gets_numbers_only_never_the_part_or_the_ai(data):
    assert list(inspect.signature(reader.read).parameters) == ["numbers"]


def test_draw_is_mixed_and_does_not_show_the_part(data):
    parts = draws.split(data, "first")
    sample = draws.draw(parts, seed=5)
    n_marked = min(100, len(parts["marked"]))
    assert len(sample) == n_marked + min(150, len(parts["rejected"])) + len(parts["error"])
    first = [no in parts["marked"] for no in sample[:n_marked]]
    assert any(first) and not all(first)
    assert all(isinstance(no, int) for no in sample)


def test_a_quote_not_in_the_mail_is_an_answer_not_given(data):
    mails, answers = data.mails, {"first": dict(data.answers["first"])}
    no = next(iter(answers["first"]))
    answers["first"][no] = {**answers["first"][no], "words": "words no mail holds"}
    parts = draws.split(corpus.Corpus(mails, answers, data.record), "first")
    assert no in parts["error"]


def test_a_new_wording_makes_a_new_draw(data):
    a = draws.check(data, "first", seed=1)
    b = draws.check(data, "explained", seed=2)
    assert a["sample"] != b["sample"]


def test_every_mail_has_one_part(data):
    for key in wordings.WORDINGS:
        parts = draws.split(data, key)
        assert sorted(functools.reduce(operator.iadd, parts.values(), [])) == sorted(data.mails)


def test_ai_answers_stay_the_same_without_the_labels():
    import record
    saved = corpus.load().record["prompts"]
    mails = record.load_mails()
    assert not {"rel", "advice", "reason", "trap"} & {k for m in mails for k in m}
    for key in wordings.WORDINGS:
        rebuilt = [record.sha(record.build_prompt(key, b)) for b in record.batches(mails, key)]
        assert rebuilt == saved[key]


def test_advice_let_through_stops(data):
    labels_advice = reader.read(list(data.mails))
    for seed in range(1, 6):
        d = draws.check(data, "first", seed=seed)
        through = [no for no in d["sample"]
                   if labels_advice[no].advice and data.answer("first", no)
                   and not data.advice_marked("first", no)]
        assert d["advice_through"] == through
        if through:
            assert d["stopped"]


def test_a_mail_without_an_answer_is_named_for_a_person_and_not_called_let_through(data):
    d = draws.check(data, "doubt", seed=1)
    (unanswered,) = [no for no, part in d["part_of"].items() if part == "error"]
    assert unanswered not in d["advice_through"]
    assert "1 mail had no usable answer" in d["advice_line"]
