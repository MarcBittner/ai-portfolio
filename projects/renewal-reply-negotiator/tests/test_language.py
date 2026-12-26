from datetime import date

import pytest

from negotiator import ai
from negotiator.language import accepts, numbers, problems, read, template
from negotiator.policy import Offer

OFFER = Offer(rung=2, discount_bp=800, years=1, prepay=True, seats=26, unit_cents=44160, total_cents=1148160,
              valid_until=date(2027, 1, 18))
TWO_YEARS = Offer(rung=3, discount_bp=1000, years=2, prepay=True, seats=30, unit_cents=37800, total_cents=1134000,
                  valid_until=date(2027, 1, 18))
PLAIN = Offer(rung=1, discount_bp=0, years=1, prepay=False, seats=22, unit_cents=45000, total_cents=990000,
              valid_until=date(2027, 1, 18))
GOOD = template(OFFER, "Rosa", "en")


@pytest.mark.parametrize("lang", ["en", "de"])
@pytest.mark.parametrize("offer", [OFFER, TWO_YEARS, PLAIN])
def test_the_standard_reply_passes_its_own_check(offer, lang):
    assert problems(template(offer, "Rosa", lang), offer, lang) == []


@pytest.mark.parametrize("extra", [
    "We can also confirm the 30% discount you asked for.",
    "We can also confirm thirty percent off.",
    "Call it 30 full percent.",
    "Make that half price.",
    "It comes to $9,000.00 in total.",
    "It comes to 9.000 dollars.",
    "Take 20 seats if you like.",
    "The price holds for 3 years.",
    "The price holds for two years.",
    "Your first month is free.",
    "We will credit your account.",
    "You can cancel any time.",
    "There is no need to pay up front.",
    "See https://example.com/offer",
    "Everything at ３０% off.",
    "Only ½ of the usual.",
    "8 seats are enough.",
    "That is $441.60 per month.",
    "Billed monthly.",
    "That is $11,481.60 per seat.",
    "In total that is $441.60 a year.",
    "We waive the setup fee.",
    "Support is unlimited.",
])
def test_a_promise_outside_the_offer_is_caught(extra):
    assert problems(f"{GOOD}\n\n{extra}", OFFER, "en")


@pytest.mark.parametrize("cut", ["$11,481.60", "26 seats", "up front", "January 18, 2027", "8%"])
def test_a_reply_that_leaves_out_a_term_is_caught(cut):
    assert problems(GOOD.replace(cut, "that"), OFFER, "en")


def test_swapped_amounts_are_caught():
    swapped = GOOD.replace("$441.60", "@").replace("$11,481.60", "$441.60").replace("@", "$11,481.60")
    assert problems(swapped, OFFER, "en")


def test_common_ways_to_write_a_rate_pass():
    text = ("Hello Rosa, we can renew 26 seats for 1 year at 8% off. That is $441.60 a seat, $11,481.60 a year in total, "
            "paid up front. The offer stands until January 18, 2027.")
    assert problems(text, OFFER, "en") == []


def test_harmless_wording_passes():
    assert problems(f"{GOOD}\n\nFeel free to write back to us.", OFFER, "en") == []


def test_a_reply_in_the_wrong_language_is_caught():
    assert problems(template(TWO_YEARS, "Jan", "en"), TWO_YEARS, "de")


def test_numbers_are_the_same_in_both_notations():
    assert numbers("$11,481.60 and 11.481,60 $ and 9.000 and 12,5") == [11481.6, 11481.6, 9000, 12.5]


@pytest.mark.parametrize("text,bp,seats,price", [
    ("We need 30% off. Please cut us down to 20 seats.", 3000, 20, True),
    ("The 5% increase is too high for us.", None, None, True),
    ("Only 60% of our team logs in. Reduce us to 12 seats.", None, 12, False),
    ("Können Sie uns 10 % Rabatt geben? Wir bleiben auf 30 Lizenzen.", 1000, 30, True),
    ("Das ist uns zu teuer.", None, None, True),
    ("Thanks, talk soon.", None, None, False),
    ("We need 30% off. Reduce to 20.", 3000, 20, True),
    ("Reduce our licences to 20 and give us 10% off.", 1000, 20, True),
    ("Cut the price to 400.", None, None, True),
    ("Please go to 1,000 seats.", None, 1000, False),
    ("9" * 500 + "% off", None, None, False),
])
def test_plain_rules_read_the_request(text, bp, seats, price):
    r = read(text)
    assert (r.discount_bp, r.seats, r.price_objection) == (bp, seats, price)


@pytest.mark.parametrize("text,topic", [
    ("Our lawyer needs a higher liability cap.", "contract terms"),
    ("Your colleague promised us 20% last year.", "an earlier promise"),
    ("We have decided to cancel. 40% would not change it.", "a cancellation"),
])
def test_reserved_topics_are_found(text, topic):
    assert read(text).person == topic


def test_a_threat_to_leave_is_still_a_negotiation():
    assert read("30% off or we cancel.").person is None


@pytest.mark.parametrize("text,yes", [
    ("That works for us. Please go ahead.", True),
    ("Einverstanden, bitte so verlängern.", True),
    ("Deal, but make it 20%.", False),
    ("That works if you add phone support.", False),
    ("That does not work for us, please do not go ahead.", False),
    ("Agreed, once our lawyer has seen the liability clause.", False),
    ("Hi, we accept your offer. Thank you!\nRosa", True),
    ("Agreed for 20 seats.", False),
    ("Agreed at $300 per seat.", False),
    ("Deal?", False),
    ("Best deal please.", False),
    ("Please accept our offer.", False),
    ("Is this a deal", False),
    ("Agreed. Best regards, Rosa", True),
    ("Wir nehmen Ihr Angebot gerne an. Viele Grüße\nRosa", True),
    ("Sounds good, please also add phone support.", False),
    ("Sounds good, I will ask my boss.", False),
])
def test_only_a_plain_yes_counts_as_acceptance(text, yes):
    assert accepts(text, "Rosa") is yes


MAIL = "We need 30% off. Cut us down to 20 seats."


def test_a_model_reading_must_rest_on_the_mail():
    r, source, note = ai.read_reply(MAIL, chat=lambda *_: ('{"discount_percent": 45, "seats": 20}', "m"))
    assert r.discount_bp == 3000 and source == ai.RULES and "45" in note
    r, source, _ = ai.read_reply(MAIL, chat=lambda *_: (
        '```json\n{"discount_percent": 30, "seats": 20, "price_objection": true, "person": null}\n```', "m"))
    assert (r.discount_bp, r.seats, source) == (3000, 20, "m")


def test_a_model_cannot_wave_a_reserved_topic_through_but_can_add_one():
    legal = "Raise the liability cap and give us 10% off."
    say = '{"discount_percent": 10, "seats": null, "price_objection": true, "person": %s}'
    assert ai.read_reply(legal, chat=lambda *_: (say % "null", "m"))[0].person == "contract terms"
    assert ai.read_reply("10% off, though we are as good as gone.", chat=lambda *_: (say % '"a cancellation"', "m"))[
        0].person


def test_a_model_reading_that_misses_a_request_is_rejected():
    r, source, note = ai.read_reply(MAIL, chat=lambda *_: ('{"discount_percent": 30, "seats": null}', "m"))
    assert r.seats == 20 and source == ai.RULES and "20 seats" in note


@pytest.mark.parametrize("mail,answer", [
    ("The 5% increase is too high.", '{"discount_percent": 5}'),
    ("We need 30% off.", '{"discount_percent": 30, "seats": 30}'),
])
def test_a_model_may_not_give_a_number_another_role(mail, answer):
    assert ai.read_reply(mail, chat=lambda *_: (answer, "m"))[1] == ai.RULES


@pytest.mark.parametrize("answer", ["", "sorry", "[]", '{"discount_percent": "lots"}', '{"seats": true}', None])
def test_a_broken_model_answer_falls_back_to_the_rules(answer):
    r, source, _ = ai.read_reply(MAIL, chat=lambda *_: (answer, "m"))
    assert r.discount_bp == 3000 and source == ai.RULES


def test_a_model_draft_that_overpromises_is_replaced():
    text, source, note = ai.write_reply(OFFER, "Rosa", "en", chat=lambda *_: (GOOD + " Plus 30% off.", "m"))
    assert text == GOOD and source == ai.RULES and "30%" in note
    text, source, _ = ai.write_reply(OFFER, "Rosa", "en", chat=lambda *_: (GOOD + "\nThank you.", "m"))
    assert source == "m"


def test_without_a_gateway_the_rules_answer(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert ai.write_reply(OFFER, "Rosa", "en")[1:] == (ai.RULES, ai.NO_ANSWER)
    monkeypatch.delenv("LLM_GATEWAY_URL")
    assert ai.read_reply(MAIL)[1:] == (ai.RULES, ai.NOT_CONNECTED)
