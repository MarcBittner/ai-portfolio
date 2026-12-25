"""Each case is small enough to decide by hand; the comment says why the answer is what it is."""

import pytest

from proofdesk.rules import Channel, Check, assess, compare_names, next_checks

MAIL = Channel("mail", "Mailbox of the controller")
CONTRACT_PHONE = Channel("phone", "Number in the signed contract")
SERVICE = Channel("service", "Bank data service", fixed=True)


def mail_phone(days):
    return Channel("sig", "Number in the email signature", set_by="mail", set_days_ago=days)


def said(channel, result="confirmed", account="NEW", signer=True):
    return Check("confirmation", channel, result, account, speaker="D. Vale", signer=signer)


NAME_OK = Check("name", "service", "full", "NEW")


def run(channels, checks, **kw):
    return assess(channels, checks, account="NEW", **kw)


def test_mail_plus_known_phone_plus_bank_name_is_verified():
    # Lose the mailbox: the phone still confirms. Lose the phone: the mailbox still confirms. The name stands on its own.
    a = run([MAIL, CONTRACT_PHONE, SERVICE], [said("mail"), said("phone"), NAME_OK])
    assert (a.status, a.takeovers) == ("verified", ["mail", "phone"])


def test_a_call_to_a_number_from_the_same_mailbox_adds_nothing():
    a = run([MAIL, mail_phone(3), SERVICE], [said("mail"), said("sig"), NAME_OK])
    assert (a.status, a.takeovers) == ("hold", ["mail"])


def test_a_number_set_long_before_the_request_is_not_the_attackers():
    # Taking the mailbox today does not rewrite a contact changed 400 days ago.
    a = run([MAIL, mail_phone(400), SERVICE], [said("mail"), said("sig"), NAME_OK])
    assert a.status == "verified"
    assert run([MAIL, mail_phone(90), SERVICE], [said("mail"), said("sig"), NAME_OK]).status == "hold"
    assert run([MAIL, mail_phone(91), SERVICE], [said("mail"), said("sig"), NAME_OK]).status == "verified"


def test_control_passes_through_a_chain_of_changes():
    second = Channel("chat", "Chat handle", set_by="sig", set_days_ago=1)
    a = run([MAIL, mail_phone(3), second, SERVICE], [said("sig"), said("chat"), NAME_OK])
    assert a.takeovers == ["mail"]


def test_channels_that_set_each_other_do_not_loop():
    a, b = Channel("a", "A", set_by="b", set_days_ago=1), Channel("b", "B", set_by="a", set_days_ago=1)
    assert run([a, b, SERVICE], [said("a"), said("b"), NAME_OK]).takeovers == ["a"]


def test_no_owner_proof_needs_no_takeover_at_all():
    # Both people confirm, but nobody has shown whose account it is.
    a = run([MAIL, CONTRACT_PHONE], [said("mail"), said("phone")])
    assert (a.status, a.takeovers) == ("hold", [])
    assert "account belongs" in a.reason


@pytest.mark.parametrize("result", ["close", "different", "timeout"])
def test_only_a_full_name_match_counts(result):
    a = run([MAIL, CONTRACT_PHONE, SERVICE], [said("mail"), said("phone"), Check("name", "service", result, "NEW")])
    assert a.status == "hold"


def test_a_letter_is_worth_what_its_channel_is_worth():
    a = run([MAIL, CONTRACT_PHONE], [said("mail"), said("phone"), Check("letter", "mail", "full", "NEW")])
    assert (a.status, a.takeovers) == ("hold", ["mail"])


def test_a_test_deposit_proves_nothing_about_the_payee():
    a = run([MAIL, CONTRACT_PHONE], [said("mail"), said("phone"), Check("deposit", "mail", "full", "NEW")])
    assert a.takeovers == []


def test_confirming_another_account_does_not_count():
    a = run([MAIL, CONTRACT_PHONE, SERVICE], [said("mail"), said("phone", account="OLD"), NAME_OK])
    assert a.status == "hold"
    assert "another account" in a.notes[1]


def test_someone_who_may_not_sign_does_not_count():
    a = run([MAIL, CONTRACT_PHONE, SERVICE], [said("mail"), said("phone", signer=False), NAME_OK])
    assert a.status == "hold"


def test_one_denial_stops_the_payment_whatever_else_is_green():
    third = Channel("third", "Second signer")
    a = run([MAIL, CONTRACT_PHONE, third, SERVICE], [said("mail"), said("third"), NAME_OK, said("phone", "denied")])
    assert a.status == "refused"


def test_a_denial_of_an_older_account_does_not_stop_this_one():
    third = Channel("third", "Second signer")
    a = run([MAIL, CONTRACT_PHONE, third, SERVICE],
            [said("mail"), said("third"), NAME_OK, said("phone", "denied", account="OLD")])
    assert a.status == "verified"


def test_the_last_answer_of_a_channel_replaces_the_one_before():
    a = run([MAIL, CONTRACT_PHONE, SERVICE], [said("mail"), said("phone", "no answer"), said("phone"), NAME_OK])
    assert a.status == "verified"


def test_a_later_yes_does_not_wipe_out_a_no():
    a = run([MAIL, CONTRACT_PHONE, SERVICE], [said("mail"), said("phone", "denied"), said("phone"), NAME_OK])
    assert a.status == "refused"


def test_an_account_used_by_another_payee_is_held():
    a = run([MAIL, CONTRACT_PHONE, SERVICE], [said("mail"), said("phone"), NAME_OK], also_used_by=["Other Ltd"])
    assert a.status == "hold"
    assert "Other Ltd" in a.reason


def test_what_if_shows_which_checks_fall():
    a = run([MAIL, mail_phone(3), CONTRACT_PHONE, SERVICE], [said("mail"), said("sig"), said("phone"), NAME_OK],
            assume=["mail"])
    assert a.fallen == [0, 1]
    assert a.controlled == ["mail", "sig"]


def test_next_check_prefers_the_one_that_settles_the_case():
    channels = [MAIL, mail_phone(3), CONTRACT_PHONE, SERVICE]
    options = next_checks(channels, [said("mail"), NAME_OK], account="NEW")
    assert [(o.channel, o.settles) for o in options] == [("phone", True), ("sig", False)]
    assert "Mailbox of the controller" in options[1].why


def test_next_check_names_both_when_two_are_missing():
    options = next_checks([MAIL, CONTRACT_PHONE, SERVICE], [said("mail")], account="NEW")
    assert {o.channel for o in options} == {"phone", "service"}
    assert not any(o.settles for o in options)
    assert all(o.helps for o in options)


@pytest.mark.parametrize(("ours", "bank", "expected"), [
    ("Bellmere Freight, Inc.", "BELLMERE FREIGHT INC", "full"),
    ("Bellmere Freight Limited", "Bellmere Freight Ltd", "full"),
    ("Smith & Sons LLC", "Smith and Sons LLC", "full"),
    ("Harrow Fund II LP", "Harrow Fund LP", "close"),
    ("Harrow Fund II LP", "Harrow Fund III LP", "close"),
    ("Bellmere Freight Inc", "Bellmere Freight LLC", "close"),
    ("Bellmere Freight Inc", "J Doe", "different"),
    ("Société Générale d'Eau SA", "SOCIETE GENERALE D EAU SA", "full"),
    ("Bellmere Freight Inc", "", "different"),
    ("Acme 北京", "Acme 上海", "close"),
    ("Acme Pay", "Acme P\u0430y", "close"),  # a Cyrillic a
    ("Ørsted", "rsted", "different"),
])
def test_names(ours, bank, expected):
    assert compare_names(ours, bank) == expected
