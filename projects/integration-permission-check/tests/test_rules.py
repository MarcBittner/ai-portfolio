import pytest

from permcheck.check import evaluate, smallest_set
from permcheck.graph import normalize
from permcheck.samples import SAMPLES

INVOICES = SAMPLES["invoices"]


def verdicts(result):
    return {p["name"]: p["verdict"] for p in result["asked"]}


def statuses(result):
    return [c["status"] for c in result["calls"]]


def test_call_is_read_the_way_the_published_list_writes_it():
    assert normalize("PUT /drives/{library}/items/{folder}:/{file}:/content") == (
        "PUT",
        "/drives/{id}/items/{id}:/{id}:/content",
    )
    assert normalize("POST /users/{u}/sendMail") == ("POST", "/users/{id}/sendmail")


def test_each_asked_permission_gets_one_of_three_verdicts():
    assert verdicts(evaluate(INVOICES)) == {
        "Mail.Read": "needed",
        "Mail.ReadWrite": "not needed",
        "Mail.Send": "not needed",
        "Sites.ReadWrite.All": "too wide",
    }


def test_smallest_set_may_name_a_permission_that_was_not_asked_for():
    assert smallest_set(INVOICES) == ["Files.ReadWrite.All", "Mail.Read"]


@pytest.mark.parametrize("key", list(SAMPLES))
def test_smallest_set_lets_every_known_call_through_and_none_of_it_is_spare(key):
    sample = SAMPLES[key]
    small = smallest_set(sample)
    assert "refused" not in statuses(evaluate(sample, small))
    for name in small:
        rest = [p for p in small if p != name]
        assert "refused" in statuses(evaluate(sample, rest)), name


def test_taking_a_needed_permission_out_refuses_exactly_its_call():
    result = evaluate(INVOICES, ["Mail.Read"])
    assert statuses(result) == ["pass", "pass", "refused"]
    assert "Files.ReadWrite.All" in result["calls"][2]["would_do"]
    assert statuses(evaluate(INVOICES, [])) == ["refused"] * 3
    assert statuses(evaluate(INVOICES, ["Mail.Read", "Files.ReadWrite.All"])) == ["pass"] * 3


def test_a_call_the_list_does_not_know_is_unknown_and_never_allowed():
    starter = SAMPLES["starter"]
    everything = [p["name"] for p in evaluate(starter)["permissions_known"]]
    result = evaluate(starter, everything)
    assert statuses(result)[-1] == "unknown"
    assert result["calls"][-1]["allowed_by"] == []
    assert result["counts"]["unknown"] == 1


def test_reads_or_changes_follows_the_name_of_the_permission():
    by_name = {p["name"]: p["access"] for p in evaluate(SAMPLES["digest"])["asked"]}
    assert by_name == {"Calendars.ReadWrite": "changes", "Mail.ReadWrite": "changes", "Mail.Send": "changes"}
    small = {p["name"]: p["access"] for p in evaluate(SAMPLES["digest"])["smallest"]}
    assert small == {"Calendars.ReadBasic": "reads", "Mail.Send": "changes"}


def test_a_permission_the_list_does_not_hold_is_rejected():
    with pytest.raises(KeyError):
        evaluate(INVOICES, ["Mail.Everything"])


def test_each_verdict_says_why_in_the_words_of_the_calls():
    reasons = {p["name"]: p["reason"] for p in evaluate(INVOICES)["asked"]}
    assert reasons["Mail.Read"] == "Needed to list the mail in the accounts department's mailbox; open the attached invoice."
    assert reasons["Mail.Send"] == "It allows none of the calls this code makes."
