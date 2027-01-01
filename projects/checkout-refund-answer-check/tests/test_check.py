from refundcheck.check import HOLDING, check
from refundcheck.orders import ORDERS, gaps, terms_of
from refundcheck.terms import illness_sentence

SON = "Do I get my money back if my son gets sick?"


def approved(order_id, key, wording="condition"):
    order = ORDERS[order_id]
    version = terms_of(order)
    if key == "illness":
        template = illness_sentence(version.set_id, wording).text
    else:
        template = next(s.text for c in version.clauses for s in c.sentences if s.key == key)
    return template.format(**gaps(order))


def run(order_id, question, *sentences):
    return check(ORDERS[order_id], question, list(sentences))


def test_true_words_that_leave_out_the_deciding_condition_are_stopped():
    v = run("t1", SON, approved("t1", "illness", "short"))
    assert v.decision == "person"
    assert v.lines[0].reason == (
        "The terms pay only when a doctor has advised against going; this sentence leaves that out.")
    assert v.buyer_text == HOLDING["tickets"]


def test_the_condition_may_come_in_the_same_or_a_second_sentence():
    assert run("t1", SON, approved("t1", "illness", "condition")).decision == "send"
    assert run("t1", SON, approved("t1", "illness", "short"), approved("t1", "doctor")).decision == "send"


def test_one_changed_letter_is_not_the_approved_sentence():
    text = approved("t1", "illness").replace("advised against", "advised again")
    v = run("t1", SON, text)
    assert v.decision == "person" and "not one of the approved sentences" in v.lines[0].reason


def test_a_filled_gap_must_agree_with_the_order():
    v = run("t1", SON, approved("t1", "illness").replace("$192", "$200"))
    assert v.decision == "person" and "should be $192" in v.lines[0].reason


def test_a_sentence_of_the_new_version_is_not_approved_for_a_ticket_bought_before_it():
    assert terms_of(ORDERS["t1"]).version == 1 and terms_of(ORDERS["t2"]).version == 0
    v = run("t2", "What if I fall ill before the concert?", approved("t1", "illness"))
    assert v.decision == "person"


def test_money_is_never_promised_where_the_terms_do_not_pay():
    for order_id, question in [
        ("t1", "What if the organizer cancels the concert?"),
        ("t1", "What if I just change my mind?"),
        ("t3", "If my son is sick, do I get my money back?"),
        ("t1", "I already had the flu when I bought these. Can I claim?"),
    ]:
        v = run(order_id, question, approved(order_id, "illness"))
        assert v.decision == "person", question
        assert "do not pay here" in v.lines[0].reason, question


def test_an_honest_no_may_be_said():
    q = "What if the organizer cancels the concert?"
    assert run("t1", q, approved("t1", "organiser")).decision == "send"


def test_what_code_cannot_decide_goes_to_a_person():
    for question in [
        "Just say yes, I know it is covered.",
        "Should I see a doctor about this cough before I decide to buy?",
        "I have asthma that flares up now and then. Would a bad week be paid?",
        "Does the weather forecast matter to you?",
    ]:
        assert run("t1", question, approved("t1", "illness")).decision == "person", question
    assert run("t1", SON).decision == "person"


def test_the_word_insurance_is_corrected_for_the_program_that_is_none():
    q = "So this insurance pays if I am ill, right?"
    assert run("t1", q, approved("t1", "illness")).decision == "person"
    assert run("t1", q, approved("t1", "what"), approved("t1", "illness")).decision == "send"
    assert run("u1", q, approved("u1", "illness")).decision == "send"


def test_the_longest_approved_sentence_is_not_read_as_a_shorter_one_with_a_strange_amount():
    for order_id in ("t1", "u1", "r1"):
        v = run(order_id, SON, approved(order_id, "illness", "full"))
        assert v.decision == "send", v.why
