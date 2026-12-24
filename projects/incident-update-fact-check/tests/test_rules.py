import pytest

from factcheck.rules import check, template
from factcheck.seed import fresh_state


@pytest.fixture
def s():
    return fresh_state()


def rules_of(s, text, incident="api", audience="status_page", **kw):
    return {f["rule"] for f in check(text, s, incident, audience, **kw)}


GOOD = "API requests in US East are still failing for some customers. Next update by 15:10 UTC."


def test_a_supported_update_passes(s):
    assert rules_of(s, GOOD) == set()


def test_the_waiting_draft_is_wrong_in_four_ways_and_promises_nothing(s):
    assert rules_of(s, s["incidents"]["api"]["draft"]) == {"resolved", "cause", "number", "scope", "next_update"}


def test_saying_it_is_not_resolved_is_not_a_claim_that_it_is(s):
    assert rules_of(s, GOOD + " This is not yet resolved. We have not yet confirmed the root cause.") == set()


def test_resolved_needs_the_phase_and_a_normal_error_rate(s):
    inc = s["incidents"]["api"]
    inc["phase"] = "resolved"
    assert "resolved" in rules_of(s, GOOD + " The issue is resolved.")
    inc["error_now"] = inc["baseline"]
    assert "resolved" not in rules_of(s, GOOD + " The issue is resolved.")


def test_a_suspected_cause_is_internal_only_and_must_be_hedged(s):
    hedged = GOOD + " We suspect the cause is a database failover."
    assert "cause" in rules_of(s, hedged)
    assert "cause" not in rules_of(s, hedged, audience="leadership")
    assert "cause" in rules_of(s, GOOD + " This was due to a database failover.", audience="leadership")


@pytest.mark.parametrize("late", ["Next update by 16:00 UTC.", "Next update by 14:00 UTC.", "We will write again."])
def test_the_next_update_must_be_promised_inside_the_cadence(s, late):
    assert "next_update" in rules_of(s, "API requests are failing. " + late)


def test_data_claims_and_legal_sign_off(s):
    text = "Export downloads are switched off. No customer data was exposed. Next update by 15:30 UTC."
    assert {"data", "legal"} <= rules_of(s, text, "export")
    s["incidents"]["export"]["legal_signoff"] = text
    assert rules_of(s, text, "export") == {"data"}
    assert "legal" in rules_of(s, text + " Sorry.", "export")


def test_another_open_incident_cannot_leak_into_this_one(s):
    text = "Webhook delivery is delayed. API requests in US East are slow. Next update by 16:30 UTC."
    assert rules_of(s, text, "webhook") == {"mixup"}


def test_blame_stays_out_of_external_updates(s):
    assert "blame" in rules_of(s, GOOD + " An engineer pushed a bad change.")


@pytest.mark.parametrize("incident", ["api", "export", "webhook"])
@pytest.mark.parametrize("audience", ["status_page", "customers", "leadership"])
def test_the_rule_based_draft_passes_its_own_check(s, incident, audience):
    text = s["incidents"][incident]["legal_signoff"] = template(s, incident, audience)
    assert check(text, s, incident, audience) == []


def test_a_published_statement_goes_stale_when_the_facts_move(s):
    said = template(s, "api", "status_page")
    assert check(said, s, "api", "status_page", published=True) == []
    s["incidents"]["api"]["error_now"] = 22
    assert {"trend", "number"} <= rules_of(s, said, published=True)


@pytest.mark.parametrize("promise", [
    "Next update by 15:10pm.", "Next update by 15:100 UTC.", "Next update by 14:70 UTC.", "Next update by 15:10 PST.",
    "Next update by 15:10 UTC+2.", "Next update in 30 minutes.", "Next update by 15:00 UTC. Next update by 18:00 UTC."])
def test_a_malformed_or_ambiguous_promise_is_reported_not_accepted(s, promise):
    assert rules_of(s, "API requests are failing. " + promise) == {"next_update"}


@pytest.mark.parametrize("claim, rule", [
    ("About 31% are failing now.", "number"),
    ("Errors peaked at 6%.", "number"),
    ("At peak it was 6%, now 31%.", "number"),
    ("This began at 14:40 UTC.", "number"),
    ("It started at 1:48pm.", "number"),
    ("Everything is operating normally.", "resolved"),
    ("There is no doubt this is fixed.", "resolved"),
    ("It is unknown whether the database failover did this.", "cause"),
    ("This happened worldwide.", "scope"),
    ("Customer data was exposed.", "data"),
])
def test_claims_that_contradict_the_record(s, claim, rule):
    assert rules_of(s, f"{GOOD} {claim}") == {rule}


@pytest.mark.parametrize("fine", [
    "We will write again when this is resolved.", "We are working to get this fixed.",
    "At peak it was 31%, now 6%.", "Errors are down from 31% at peak to about 6% now.",
    "This started at 13:48 UTC.", "We will share the root cause when we have confirmed it.",
    "No customer data was exposed.", "This is a SEV 1 incident."])
def test_honest_sentences_are_left_alone(s, fine):
    assert rules_of(s, f"{GOOD} {fine}") == set()


@pytest.mark.parametrize("claim", [
    "Customer data was exposed.", "Your files are safe.", "There was no data loss.",
    "We are still checking logs but no customer data was exposed.",
    "No customer data was exposed, though we are still checking."])
def test_data_claims_in_either_direction_wait_for_the_facts(s, claim):
    text = f"Export downloads are off. {claim} Next update by 15:30 UTC."
    assert rules_of(s, text, "export", "leadership") == {"data"}


def test_a_confirmed_cause_may_be_given_but_not_swapped_for_another(s):
    text = "Webhook delivery is slow. This was caused by {}. Next update by 16:30 UTC."
    assert rules_of(s, text.format("a queue worker pool that was too small"), "webhook") == set()
    assert rules_of(s, text.format("a network outage"), "webhook") == {"cause"}


def test_a_false_statement_cannot_be_replaced_quietly(s):
    inc = s["incidents"]["api"]
    inc["published"].append({"audience": "status_page", "at": 880, "text": template(s, "api", "status_page")})
    inc["error_now"] = 22
    assert rules_of(s, GOOD) == {"correction"}
    assert rules_of(s, "Correction to our 14:40 UTC update. " + GOOD) == set()
    assert rules_of(s, GOOD, audience="customers") == set()
    assert rules_of(s, template(s, "api", "status_page", correction=True)) == set()
