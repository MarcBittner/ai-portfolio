import pytest

from guardforce import letter
from guardforce.engine import review
from guardforce.sample import sample
from guardforce.tables import read_case

GOOD = ("We have checked this week's invoice against the post orders and the clock records.\n\n"
        "We will release {PAY_NOW} now. We dispute {DISPUTED}. We hold {HELD} until you show us who was on post, "
        "and we need that by {DECIDE_BY}. "
        "We took off a service credit of {CREDIT}. This letter is also a {STEP}.\n\nPlease send a corrected invoice.")


@pytest.fixture
def result():
    return review(read_case(sample()))


def write(result, text):
    return letter.write(result, chat=lambda *a: (text, "test model"))


def test_a_good_draft_gets_its_figures_from_the_rules(result):
    out = write(result, GOOD)
    assert out["by_model"] and out["source"] == "test model"
    assert "release $20,320.80 now" in out["text"] and "by December 24, 2026" in out["text"]
    assert "Written warning" in out["text"] and "{" not in out["text"]
    assert "officer 131, Parking patrol, Fri 22:00 to Sat 06:00" in out["text"]
    assert "- Main lobby, Wed 05:15 to Wed 06:00: 45 min, $112.50" in out["text"]


@pytest.mark.parametrize(("change", "why"), [
    (("{DISPUTED}", "$1,600"), "figure"),
    (("{HELD}", "some of it"), "HELD"),
    (("corrected invoice", "corrected invoice for {TOTAL}"), "TOTAL"),
    (("Please send", "This is fraud. Please send"), "fraud"),
    (("We will release {PAY_NOW} now. We dispute {DISPUTED}", "We will release {DISPUTED} now. We dispute {PAY_NOW}"),
     "wrong"),
    (("We will release {PAY_NOW}", "We will not release {PAY_NOW}"), "wrong"),
    (("We dispute {DISPUTED}", "We no longer dispute {DISPUTED}"), "wrong"),
    (("Please send", "You owe us two thousand dollars. Please send"), "figure"),
    (("Please send", "We found eleven errors. Please send"), "figure"),
    (("Please send", "You lied. Please send"), "lied"),
])
def test_a_draft_that_fails_a_check_is_replaced_by_the_template(result, change, why):
    out = write(result, GOOD.replace(*change))
    assert not out["by_model"] and why in out["checked"]
    assert "$20,320.80" in out["text"]


def test_no_model_and_a_dead_model_give_the_template(result, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert letter.write(result)["checked"] == "No language model is connected."
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    out = letter.write(result)
    assert not out["by_model"] and "did not answer" in out["checked"] and "$20,320.80" in out["text"]


def test_a_clean_invoice_gets_no_dispute():
    from build import run
    out = letter.write(run())
    assert "in full" in out["text"] and "dispute" not in out["text"]
