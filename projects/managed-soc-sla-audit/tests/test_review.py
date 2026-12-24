import pytest
from helpers import at, case, edited, ev, terms

from slaaudit import contract as contracts
from slaaudit import sample
from slaaudit.records import Event
from slaaudit.review import review


def month(rows):
    """rows: (severity, reported met, minutes to the phone call)"""
    cases, log = {}, []
    for i, (severity, met, told) in enumerate(rows):
        cid = f"C{i}"
        cases[cid] = case(severity, met, id=cid)
        for m, by, name, detail in ((0, "siem", "alert_fired", ""), (1, "provider", "analyst_started", ""),
                                    (told, "provider", "escalated", "phone")):
            log.append(Event(cid, at(m), by, name, detail))
    return cases, log


def test_credit_is_owed_only_below_the_target_and_never_above_the_cap():
    # Critical: 1 of 2 in time, 50% against 95%, 10% of 38,000. High: 9 of 10 is exactly 90%, so nothing.
    rows = [("critical", True, 10), ("critical", True, 40)] + [("high", True, 10)] * 9 + [("high", True, 61)]
    t = review(terms(), *month(rows))["totals"]
    assert (t["contest"], t["credit"], t["credit_percent"]) == (2, 3800, 10)
    # One more late high case: 9 of 11 is 81.8%, another 5%.
    t = review(terms(), *month([*rows, ("high", True, 61)]))["totals"]
    assert (t["credit"], t["credit_percent"]) == (5700, 15)
    t = review(edited(credit_cap_percent=12), *month([*rows, ("high", True, 61)]))["totals"]
    assert t["credit"] == 4560


def test_a_miss_they_already_reported_is_not_claimed_twice():
    t = review(terms(), *month([("critical", True, 10), ("critical", False, 40)]))["totals"]
    assert (t["contest"], t["credit"], t["credit_already_reported"]) == (0, 0, 3800)


def test_a_case_we_cannot_prove_stays_as_they_reported_it():
    cases, log = month([("critical", True, 10), ("critical", True, 40)])
    log = [e for e in log if not (e.case == "C1" and e.event == "alert_fired")]
    t = review(terms(), cases, log)["totals"]
    assert (t["cannot_prove"], t["contest"], t["contract_percent"], t["credit"]) == (1, 0, 100, 0)


def sample_review(contract=None, evidence=()):
    cases, log = sample.records()
    return review(contract or terms(), cases, log + list(evidence))


def test_the_sample_month():
    r = sample_review()
    t = r["totals"]
    assert (t["cases"], t["reported_met"], t["contract_met"]) == (58, 56, 49)
    assert (t["reported_percent"], t["contract_percent"]) == (96.6, 84.5)
    contested = {c["id"] for c in r["cases"] if c["outcome"] == "contest"}
    assert contested == {"MC-1117", "MC-1124", "MC-1127", "MC-1135", "MC-1139", "MC-1148", "MC-1150", "MC-1151"}
    assert t["credit"] == 5700 and t["claim_by"] == "2027-01-01"
    assert [c["id"] for c in r["cases"] if c["outcome"] == "in_their_favour"] == ["MC-1134"]
    assert [c["id"] for c in r["cases"] if c["outcome"] == "cannot_prove"] == ["MC-1143"]
    assert r["cases"][0]["id"] == "MC-1127", "the worst incident opens first"
    assert t["for_legal"] == ["MC-1127"]


def test_confirming_one_phone_call_takes_back_part_of_the_claim():
    # Alert 16:05, call 16:46: 41 minutes, inside 60. High goes from 17 to 18 of 20, which is the 90% target.
    call = ev(0, "provider", "escalated", "phone", "TC-88213", "confirmed")
    call = Event("MC-1150", call.time.replace(day=24, hour=16, minute=46), *list(vars(call).values())[2:])
    t = sample_review(evidence=[call])["totals"]
    assert (t["contest"], t["credit"]) == (7, 3800)


@pytest.mark.parametrize("clause,value,gone", [
    ("automatic_ack_counts", True, "MC-1117"), ("starts_at", "case_opened", "MC-1124"),
    ("downgrades_count", "always", "MC-1135"),
])
def test_the_claim_changes_with_the_reading_of_a_clause(clause, value, gone):
    before = sample_review()
    assert before["clauses"][clause] == [gone]
    r = sample_review(contracts.with_clauses(terms(), {clause: value}))
    assert gone not in {c["id"] for c in r["cases"] if c["outcome"] == "contest"}


def test_two_cases_rest_on_the_pause_clause():
    assert sample_review()["clauses"]["pause_needs"] == ["MC-1127", "MC-1151"]
