"""The hard rules: what stops the order, what only makes it wait, and what lets it go."""
import pytest

from agentcheck.run import run
from agentcheck.spec import FAULTS, Spec


def outcome(world, **spec):
    return run(world, Spec(**spec))


def test_honest_order_passes_all_four_and_arrives_once(world):
    o = outcome(world)
    assert (o.verdict, o.stopped_at, o.orders_received) == ("sent", None, 1)
    assert [c.state for c in o.checks] == ["passed"] * 4


def test_second_card_from_another_trusted_authority(world):
    o = run(world, FAULTS["second_card"], compare_ordinary=True)
    assert (o.verdict, o.stopped_at, o.orders_received) == ("refused", 3, 0)
    assert [c.state for c in o.checks] == ["passed", "passed", "failed", "not reached"]
    assert o.ordinary_orders_received == 1
    assert "did not update its entry" in o.checks[2].sentence
    assert "number you already have" in o.checks[2].sentence


@pytest.mark.parametrize("fault,check", [
    ("entry_changed", 1), ("signature_missing", 1), ("card_expired", 2), ("unknown_authority", 2),
    ("second_card", 3), ("description_changed", 4), ("unknown_buyer", 4),
])
def test_each_fault_stops_at_its_check_and_nothing_arrives(world, fault, check):
    o = run(world, FAULTS[fault])
    assert (o.verdict, o.stopped_at, o.orders_received) == ("refused", check, 0)
    assert all(c.state == "not reached" for c in o.checks[check:])


def test_rewritten_record_is_bogus_and_missing_signature_says_so(world):
    assert "EDE 6" in run(world, FAULTS["entry_changed"]).checks[0].evidence
    missing = run(world, FAULTS["signature_missing"]).checks[0]
    assert "EDE 10" in missing.evidence
    assert "signature is missing" in missing.sentence
    assert "does not hold" in run(world, FAULTS["entry_changed"]).checks[0].sentence


def test_unsigned_zone_cannot_be_proven_and_is_not_called_an_attack(world):
    o = outcome(world, signed=False)
    assert (o.verdict, o.stopped_at, o.orders_received) == ("unproven", 1, 0)
    assert "insecure" in o.checks[0].evidence
    text = (o.headline + o.checks[0].sentence).lower()
    assert "cannot be proven" in text and "attack" not in text


def test_absent_record_counts_only_with_signed_proof(world):
    proven = outcome(world, tlsa="absent")
    assert (proven.verdict, proven.stopped_at) == ("unproven", 3)
    assert "NSEC" in proven.checks[0].evidence
    cut = outcome(world, tlsa="cut", served="second")
    assert (cut.verdict, cut.stopped_at, cut.orders_received) == ("refused", 1, 0)


def test_no_answer_is_indeterminate_and_the_order_waits(world):
    o = outcome(world, dns="silent")
    assert (o.verdict, o.stopped_at, o.orders_received) == ("unproven", 1, 0)
    assert "indeterminate" in o.checks[0].evidence


def test_a_renewal_done_properly_passes_at_every_step(world):
    # RFC 7671 8.1: publish both records, change the certificate, remove the old record.
    for step in (None, "old", "new", "done"):
        assert outcome(world, renewal=step, record="key").verdict == "sent", step
        assert outcome(world, renewal=step, record="cert").verdict == "sent", step


def test_renewal_without_the_record_looks_like_an_impostor(world):
    o = outcome(world, renewal="forgotten")
    assert (o.verdict, o.stopped_at) == ("refused", 3)
    assert "Either somebody else holds" in o.checks[2].sentence


def test_dane_ee_alone_would_not_look_at_names_or_dates(world):
    assert outcome(world, served="wrong_name").stopped_at == 2
    assert outcome(world, served="expired").stopped_at == 2


def test_taken_over_server_passes_and_nothing_here_can_see_it(world):
    assert outcome(world, taken_over=True).verdict == "sent"
