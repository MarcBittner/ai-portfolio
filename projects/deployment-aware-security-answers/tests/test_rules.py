from datetime import date

import pytest

from answerdesk import data
from answerdesk.rules import add_workdays, false_claims, schedule, stale


def test_an_answer_is_judged_by_its_claims_for_one_deployment():
    ours = {"key_holder": "vendor"}
    assert false_claims(ours, "saas") == []
    assert false_claims(ours, "cloud") == [{"draft": "We hold the encryption keys.",
                                            "truth": "You hold the encryption keys."}]


def test_every_claim_must_hold():
    both = {"key_holder": "customer", "outbound": "metrics"}
    assert false_claims(both, "cloud") == []
    assert len(false_claims(both, "onprem")) == 1


def test_evidence_expires_after_its_limit_only():
    assert stale(date(2026, 2, 28), 365, date(2027, 3, 1))
    assert not stale(date(2026, 3, 1), 365, date(2027, 3, 1))
    assert not stale(date(2020, 1, 1), None, date(2027, 3, 1))


def test_workdays_skip_weekends():
    assert add_workdays(date(2027, 3, 5), 1) == date(2027, 3, 8)
    assert add_workdays(date(2027, 3, 8), -1) == date(2027, 3, 5)
    assert add_workdays(date(2027, 3, 5), 0) == date(2027, 3, 5)


def request(rid, team, left, needs, escalated=False):
    return {"id": rid, "team": team, "left": left, "needs": needs, "escalated": escalated}


def test_a_team_writes_the_same_answer_once_for_all_who_wait_for_it():
    q = [request(1, "A", 2, "x"), request(2, "A", 2, "x"), request(3, "A", 1, "z")]
    assert schedule(q, date(2027, 3, 1)) == {1: date(2027, 3, 2), 2: date(2027, 3, 2), 3: date(2027, 3, 3)}
    assert q[0]["left"] == 2


def test_a_team_works_one_request_after_another_and_escalations_run_beside_it():
    today = date(2027, 3, 1)
    q = [request(1, "A", 2, "x"), request(2, "B", 1, "y"), request(3, "A", 3, "z")]
    assert schedule(q, today) == {1: date(2027, 3, 2), 2: date(2027, 3, 1), 3: date(2027, 3, 5)}
    q[2]["escalated"] = True
    assert schedule(q, today)[3] == date(2027, 3, 3)


@pytest.mark.parametrize("entry", data.LIBRARY, ids=lambda e: e[0])
def test_library_claims_cover_the_topic_and_use_known_facts(entry):
    _, topic, _, claims, _ = entry
    assert set(claims) == set(data.TOPICS[topic][2])
    assert all(code in data.SAYS[key] for key, code in claims.items())


def test_every_fact_has_a_sentence_for_every_model():
    for key, by_model in data.FACTS.items():
        assert set(by_model) == set(data.MODELS)
        assert all(code in data.SAYS[key] for code in by_model.values())
