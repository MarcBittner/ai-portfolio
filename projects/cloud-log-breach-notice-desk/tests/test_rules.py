"""The decision: who must be told, and by what day. Written before the code."""

from datetime import date

import pytest

from breachdesk import rules

FOUND = date(2026, 11, 10)


def clients(n, state="OR", agency="larkspur"):
    return {f"{agency}-{i}": state for i in range(n)}


def notices(found=FOUND, today=FOUND, n=10, **kw):
    out = rules.agency_clocks("larkspur", clients(n, **kw), found, today)
    return {c["party"]: c for c in out}


@pytest.mark.parametrize("n,with_individuals", [(499, False), (500, True), (501, True)])
def test_secretary_at_500_or_more(n, with_individuals):
    hhs = notices(n=n)["hhs"]
    assert hhs["due"] == (date(2027, 1, 9) if with_individuals else date(2027, 3, 1))
    assert hhs["annual_log"] is not with_individuals


@pytest.mark.parametrize("n,media", [(499, False), (500, False), (501, True)])
def test_media_only_above_500_residents_of_one_state(n, media):
    assert ("media" in notices(n=n)) is media


def test_media_counts_one_state_not_the_total():
    people = {**clients(400, "OR"), **{f"w{i}": "WA" for i in range(200)}}
    parties = {c["party"] for c in rules.agency_clocks("larkspur", people, FOUND, FOUND)}
    assert "media" not in parties and "hhs" in parties


def test_day_60_on_a_saturday_is_not_moved():
    ind = notices()["individuals"]
    assert ind["due"] == date(2027, 1, 9)
    assert ind["due"].strftime("%A") == "Saturday"
    assert "weekend" in ind["note"]


def test_noticing_late_does_not_move_discovery():
    late = rules.assess_dates("nine_days")
    assert late["discovered"] == FOUND
    assert late["today"] == date(2026, 11, 19)
    by = {c["party"]: c for c in rules.agency_clocks("larkspur", clients(3), late["discovered"], late["today"])}
    assert by["contract"]["days_left"] == -4 and by["contract"]["overdue"]
    assert by["individuals"]["days_left"] == 51


def test_no_clients_no_notices():
    assert rules.agency_clocks("larkspur", {}, FOUND, FOUND) == []


def read(client, agency="larkspur", auth="OAuth", own=True, cut=False):
    return {"agency": agency, "auth": auth, "by_account": own, "cut": cut,
            "clients": {client: "OR"}}


def facts(**kw):
    return rules.Facts(**kw)


def test_encrypted_with_a_key_not_taken_is_not_unsecured():
    reads = [read("a"), read("b", "osprey")]
    scope = rules.scope(reads, facts(encrypted="larkspur"))
    assert set(scope["reached"]) == {"osprey"}
    assert scope["taken_out"]["larkspur"] == 1


def test_nurse_exception_covers_only_own_agency_within_the_normal_role():
    reads = [read("a"), read("b", auth="AccountKey"), read("c", "tamarack")]
    scope = rules.scope(reads, facts(reader="nurse"))
    assert set(scope["reached"]["larkspur"]) == {"b"}
    assert set(scope["reached"]["tamarack"]) == {"c"}


def test_broken_download_keeps_a_client_with_one_complete_read():
    reads = [read("a", cut=True), read("b", cut=True), read("b")]
    scope = rules.scope(reads, facts(download="broke_off"))
    assert set(scope["reached"]["larkspur"]) == {"b"}


def test_low_probability_needs_all_four_answers_and_a_person():
    four = {"nature": "low", "recipient": "low", "viewed": "low", "mitigated": "low"}
    assert not facts(**four).concluded_low
    assert facts(**four, conclude_low=True).concluded_low
    with pytest.raises(ValueError):
        facts(nature="low", conclude_low=True)
