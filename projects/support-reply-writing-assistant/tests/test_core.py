from assist import evaluate, model_edits, rules
from assist.complete import PhraseModel
from assist.redact import redact
from assist.samples import TICKETS


def test_redacts_email_card_and_phone():
    text, found = redact("mail a.b@example.com, card 4242 4242 4242 4242, call (555) 013-4477.")
    assert [f["kind"] for f in found] == ["EMAIL", "CARD", "PHONE"]
    assert "4242" not in text and "example.com" not in text and "4477" not in text


def test_order_number_is_not_a_card():
    assert redact("order 1234 5678 9012 3456")[1] == []


def test_every_drafted_ticket_gets_suggestions():
    for t in TICKETS:
        if t["draft"]:
            assert rules.suggest(t["draft"]), t["id"]


def test_suggestions_do_not_overlap_and_quote_the_text():
    for t in TICKETS:
        last = 0
        for e in rules.suggest(t["draft"]):
            assert e["start"] >= last and t["draft"][e["start"] : e["end"]] == e["original"]
            last = e["end"]


def test_clean_reply_gets_nothing():
    assert rules.suggest("Thanks for your patience. I have started the refund.") == []


def test_autocomplete_finishes_a_word_and_stays_quiet_when_unsure():
    m = PhraseModel()
    assert m.complete("Thanks for reach").startswith("ing out")
    assert m.complete("Zebra quantum ") == ""
    assert m.complete("") == ""


def test_autocomplete_carries_on_after_an_accepted_suggestion():
    m, text = PhraseModel(), "Thanks for reach"
    for _ in range(3):
        text += m.complete(text)
    assert text.startswith("Thanks for reaching out, and sorry")


def test_gate_blocks_the_worse_candidate_and_ships_the_better_one():
    assert [c["ship"] for c in evaluate.report()["candidates"]] == [False, True]


def test_model_answer_is_parsed_even_with_surrounding_prose():
    assert model_edits.parse('Sure [note]: [{"original":"a","replacement":"b"}]') == [{"original": "a", "replacement": "b"}]
    assert model_edits.parse("no json here") == []


def test_checks_block_invented_content():
    text = "Hi [EMAIL_1], you where charged twice."
    bad = [
        ("not there", "x"), ("charged twice", "charged 49 dollars twice"), ("charged twice", "charged twice, we guarantee a fix"),
        ("Hi [EMAIL_1]", "Hi there"), ("twice", "twice, see https://example.com/x"),
    ]
    accepted, rejected = model_edits.verify(text, [{"original": o, "replacement": r} for o, r in bad])
    assert accepted == [] and len(rejected) == len(bad)
    assert model_edits.verify(text, [{"original": "you where", "replacement": "you were"}])[0]
