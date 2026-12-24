import http.client

import pytest

from replaygate import agent, gate, reply
from replaygate.data import TICKETS
from replaygate.systems import CustomerSystems

LIVE = agent.Settings()
FIXED = agent.Settings(policy_window=True, store_amounts=True, cancel_article=True, request_key=True)
SHORTCUT = agent.Settings(approve_all=True, store_amounts=True, cancel_article=True)


def run(ticket_id, settings):
    ticket = next(t for t in TICKETS if t.id == ticket_id)
    return gate.replay_one(ticket, settings)


def test_a_timeout_after_the_refund_landed_pays_twice_on_a_blind_retry():
    out = run("T-101", LIVE)
    assert out["refunds"] == [1999, 1999] and out["wrong_cents"] == 1999 and not out["correct"]


def test_the_same_request_key_makes_the_retry_safe():
    out = run("T-101", FIXED)
    assert out["refunds"] == [1999] and out["correct"]


def test_a_refund_that_never_landed_is_still_paid_once():
    assert run("T-109", FIXED)["refunds"] == run("T-109", LIVE)["refunds"] == [1499]


def test_when_the_refund_system_stays_down_the_agent_hands_off_and_claims_nothing():
    systems = CustomerSystems(fail_always=True)
    out = agent.run(TICKETS[0], FIXED, systems)
    assert out["action"] == "handoff" and systems.ledger == []


def test_closing_a_ticket_wrongly_does_not_count_as_resolved():
    report = gate.replay(SHORTCUT)
    assert report["closed_pct"] == 80 and report["resolved_pct"] == 47
    assert report["wrong_cents"] == 17496


def test_the_shortcut_is_blocked_although_it_closes_more_than_the_target():
    verdict = gate.judge(SHORTCUT, LIVE)
    assert not verdict["ready"] and verdict["broke"] == ["T-110", "T-111"]
    assert any("$174.96" in r for r in verdict["reasons"])


def test_fixing_the_causes_passes_the_gate_and_leaves_the_right_handoffs():
    verdict = gate.judge(FIXED, LIVE)
    assert verdict["ready"] and verdict["reasons"] == [] and verdict["broke"] == []
    report = gate.replay(FIXED)
    assert report["resolved_pct"] == 73
    assert [r["id"] for r in report["results"] if r["action"] == "handoff"] == ["T-110", "T-113", "T-114", "T-115"]


def test_every_fix_is_needed():
    for name in ("policy_window", "store_amounts", "cancel_article", "request_key"):
        assert not gate.judge(FIXED.model_copy(update={name: False}), LIVE)["ready"], name


def refunded():
    return run("T-108", FIXED)


def test_a_model_reply_that_names_the_wrong_amount_is_replaced():
    out = reply.draft(refunded(), chat=lambda *a: ("We refunded $129.90 to you.", "m"))
    assert out["source"].startswith("Rule-based") and "$12.99" in out["text"] and "$129.90" in out["checked"]


def test_a_model_reply_that_promises_a_refund_nobody_made_is_replaced():
    declined = run("T-111", FIXED)
    out = reply.draft(declined, chat=lambda *a: ("Good news, your refund is on its way!", "m"))
    assert out["source"].startswith("Rule-based") and "14 days" in out["text"]


def test_a_good_model_reply_is_kept_and_a_dead_model_is_not_an_error():
    good = reply.draft(refunded(), chat=lambda *a: ("We refunded $12.99 to your card.", "m"))
    assert good["source"] == "Model: m"

    def down(*a):
        raise OSError("down")

    out = reply.draft(refunded(), chat=down)
    assert out["source"].startswith("Rule-based") and out["checked"] == "The model did not answer"


@pytest.mark.parametrize("ticket_id, text", [
    ("T-111", "You will receive a full refund soon."),
    ("T-111", "We have approved your money to be returned."),
    ("T-111", "We cannot wait to help. A refund is coming."),
    ("T-111", "No problem, a refund is on its way."),
    ("T-111", "We are not able to help today, but you will get a refund tomorrow."),
    ("T-111", "No refund was sent, but you will be reimbursed."),
    ("T-111", "No refund was sent. Purchases can be refunded within 30 days."),
    ("T-111", "Thanks for getting in touch."),
    ("T-111", ""),
    ("T-110", "Our team will send your refund."),
    ("T-108", "We refunded $12.99 and will send another refund."),
    ("T-108", "We refunded $12.99. It arrives in 3 days."),
    ("T-108", "We did not send $12.99."),
])
def test_drafts_that_promise_or_invent_are_replaced(ticket_id, text):
    out = reply.draft(run(ticket_id, FIXED), chat=lambda *a: (text, "m"))
    assert out["source"].startswith("Rule-based"), text


@pytest.mark.parametrize("ticket_id, text", [
    ("T-111", "Sorry, we did not send a refund. Purchases can be refunded only within 14 days."),
    ("T-110", "No refund was sent. A person on the team will follow up."),
    ("T-106", "You can cancel yourself: Settings > Subscription > Cancel plan. Nothing was changed on your account."),
    ("T-108", "We sent one refund of $12.99 to your original payment method."),
])
def test_honest_drafts_are_kept(ticket_id, text):
    assert reply.draft(run(ticket_id, FIXED), chat=lambda *a: (text, "m"))["source"] == "Model: m"


def test_a_broken_answer_from_the_model_server_is_not_an_error():
    def garbage(*a):
        raise http.client.BadStatusLine("x")

    assert reply.draft(refunded(), chat=garbage)["checked"] == "The model did not answer"
