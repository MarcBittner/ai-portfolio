"""The traps for hiding numbers, written before the masking code."""
from dispute_form.masking import mask, unmask

CARD = "0042731388904476"
ACCOUNTS = [{"number": "2005883417", "card": CARD}]


def run(text):
    return mask(text, ACCOUNTS, "4417730")


def hidden(text, secret):
    masked, _ = run(text)
    return secret not in masked and "".join(c for c in secret if c.isdigit())[:12] not in "".join(
        c for c in masked if c.isdigit())


def test_card_with_spaces():
    assert hidden("card 0042 7313 8890 4476 thanks", "0042 7313 8890 4476")


def test_card_with_dashes():
    assert hidden("card 0042-7313-8890-4476.", "0042-7313-8890-4476")


def test_card_over_a_line_break():
    assert hidden("card 0042 7313\n8890 4476 ok", "0042 7313\n8890 4476")


def test_card_with_one_digit_missing():
    assert hidden("card no 0042 7313 8890 447 I think", "0042 7313 8890 447")


def test_someone_elses_card_with_one_digit_missing():
    assert hidden("the card 0099 1111 2222 333 was used", "0099 1111 2222 333")


def test_ending_in_stays_usable():
    assert "ending in 4476" in run("the card ending in 4476")[0]


def test_an_order_number_that_fails_the_check_digit_stays():
    assert "7712904431228850" in run("order 7712904431228850 was never mine")[0]


def test_amount_and_date_stay():
    text = "$1,284.20 on 12/28/2026, and 84.20 on Dec 27 2026"
    assert run(text)[0] == text


def test_account_member_phone_and_tax_numbers():
    text = "acct 2005883417, member 4417730, call (555) 555-0143 or 555.555.0177, SSN 000-12-3456"
    masked, table = run(text)
    for tag in ("[ACCOUNT-1]", "[MEMBER-1]", "[PHONE-1]", "[PHONE-2]", "[TAX-1]"):
        assert tag in masked
    assert unmask(masked, table) == text


def test_the_same_number_gets_the_same_tag():
    masked, table = run("0042 7313 8890 4476 again 0042 7313 8890 4476")
    assert masked.count("[CARD-1]") == 2 and len(table) == 1
