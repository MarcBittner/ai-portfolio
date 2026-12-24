from datetime import date, timedelta

import pytest

from closeout.apps import TimedOut
from closeout.engine import EVIDENCE_LIMIT, Case, Refused, last_friday


@pytest.fixture
def case() -> Case:
    return Case()


def status(case: Case, key: str) -> str:
    return case.accounts[key]["status"]


def finish(case: Case) -> None:
    case.run()
    case.transfer("social", "E-1007")
    case.remove("cloud")
    case.rotate_secrets()


def test_disabled_sso_leaves_ways_in(case):
    assert case.ways_in() > 0
    assert case.sso_disabled


def test_run_removes_what_it_can_and_leaves_the_two_hard_ones_open(case):
    case.run()
    assert [k for k, a in case.accounts.items() if a["status"] != "verified"] == ["social", "cloud"]
    assert status(case, "social") == "refused"
    assert status(case, "cloud") == "unknown"


def test_a_token_that_survives_member_removal_is_found_and_revoked(case):
    case.remove("code")
    assert status(case, "code") == "verified"
    assert not case.apps["code"].read()
    assert any("still showed" in e["proof"] for e in case.evidence)


def test_an_ok_answer_is_not_proof(case):
    case.apps["chat"].revoke = lambda credential: None
    case.apps["chat"].remove = lambda: None
    with pytest.raises(Refused) as refused:
        case.remove("chat")
    assert refused.value.code == 409
    assert status(case, "chat") != "verified"


def test_only_owner_cannot_be_removed(case):
    with pytest.raises(Refused) as refused:
        case.remove("social")
    assert refused.value.code == 409
    assert case.apps["social"].read()


@pytest.mark.parametrize("new_owner", ["E-1042", "E-0990", "nobody"])
def test_new_owner_must_be_current_staff_and_not_the_leaver(case, new_owner):
    with pytest.raises(Refused) as refused:
        case.transfer("social", new_owner)
    assert refused.value.code == 422
    assert case.apps["social"].read()


def test_transfer_then_remove(case):
    case.transfer("social", "E-1007")
    assert status(case, "social") == "verified"
    assert case.apps["social"].owners == ["E-1007"]


def test_timeout_is_not_success_and_retry_recovers(case):
    with pytest.raises(TimedOut):
        case.remove("cloud")
    assert status(case, "cloud") == "unknown"
    assert any("cloud" in b.lower() for b in case.blockers())
    case.remove("cloud")
    assert status(case, "cloud") == "verified"


def test_secrets_are_not_rotated_while_the_vault_is_still_open(case):
    with pytest.raises(Refused) as refused:
        case.rotate_secrets()
    assert refused.value.code == 409
    assert not any(s["rotated"] for s in case.secrets)


def test_close_is_refused_and_names_every_blocker(case):
    case.run()
    with pytest.raises(Refused) as refused:
        case.close()
    text = str(refused.value)
    assert "Social publishing" in text and "Cloud console" in text and "Stream ingest key" in text
    assert not case.closed


def test_close_keeps_missing_laptop_and_late_use_as_open_follow_ups(case):
    finish(case)
    case.close()
    assert case.closed
    assert {f["key"] for f in case.follow_ups if f["open"]} == {"laptop", "late-use"}


def test_laptop_needs_the_right_asset_tag_and_closes_its_follow_up(case):
    finish(case)
    case.close()
    with pytest.raises(Refused) as refused:
        case.receive_laptop("LT-9999")
    assert refused.value.code == 422
    case.receive_laptop(" lt-0387 ")
    assert [f["key"] for f in case.follow_ups if f["open"]] == ["late-use"]


def test_closed_ticket_is_frozen(case):
    finish(case)
    case.close()
    before = len(case.evidence)
    for action in (case.run, case.close, case.rotate_secrets):
        with pytest.raises(Refused):
            action()
    assert len(case.evidence) == before


def test_running_twice_changes_nothing_already_verified(case):
    case.run()
    case.run()
    removed = [e for e in case.evidence if e["item"] == "Team chat" and e["result"] == "verified removed"]
    assert len(removed) == 1
    assert status(case, "cloud") == "verified"


def test_ticket_cannot_close_while_the_laptop_lock_was_never_sent(case):
    for key in case.accounts:
        if key not in ("social", "cloud"):
            case.remove(key)
    case.transfer("social", "E-1007")
    with pytest.raises(TimedOut):
        case.remove("cloud")
    case.remove("cloud")
    case.rotate_secrets()
    with pytest.raises(Refused) as refused:
        case.close()
    assert "Laptop LT-0387: lock not sent" in str(refused.value)
    assert not case.view()["ready"]
    case.run()
    case.close()
    assert case.closed


def test_a_returned_laptop_needs_no_lock_and_no_follow_up(case):
    case.receive_laptop("LT-0387")
    finish(case)
    case.close()
    assert not any(e["result"] == "lock sent" for e in case.evidence)
    assert [f["key"] for f in case.follow_ups] == ["late-use"]


@pytest.mark.parametrize("offset", range(7))
def test_the_token_use_after_the_last_day_is_in_the_past_on_each_weekday(offset):
    today = date(2026, 12, 21) + timedelta(days=offset)
    left = last_friday(today)
    assert left.weekday() == 4
    assert left + timedelta(days=1) < today


def test_evidence_says_what_was_found_before_the_removal(case):
    case.remove("chat")
    assert case.evidence[-1]["proof"].startswith("Found: signed-in phone app, desktop session.")


def test_a_timeout_after_the_removal_was_sent_still_counts_as_unknown(case):
    app = case.apps["chat"]
    remove = app.remove

    def remove_then_hang():
        remove()
        app.timeouts = 1

    app.remove = remove_then_hang
    with pytest.raises(TimedOut):
        case.remove("chat")
    assert status(case, "chat") == "unknown"
    app.remove = remove
    case.remove("chat")
    assert status(case, "chat") == "verified"


def test_evidence_of_one_ticket_is_bounded(case):
    with pytest.raises(Refused, match="limit"):
        for _ in range(EVIDENCE_LIMIT + 1):
            try:
                case.remove("social")
            except Refused as e:
                if "limit" in str(e):
                    raise
    assert len(case.evidence) <= EVIDENCE_LIMIT
