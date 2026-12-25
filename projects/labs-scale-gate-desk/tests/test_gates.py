import pytest
from helpers import bet, evidence, folio

from gatedesk.gates import judge


def verdict(b, **k):
    return judge(b, folio([b], **k).rules)


def failed(j):
    return [c.key for c in j.checks if not c.ok]


def test_a_bet_with_all_five_proofs_gets_what_its_lead_asked_for():
    assert verdict(bet()).verdict == "transfer"
    assert verdict(bet(asks="scale", evidence=evidence(active_users=60))).verdict == "scale"


def test_scale_needs_more_use_than_transfer():
    # 50 of 100 is enough at 40 percent, not at 60.
    j = verdict(bet(asks="scale"))
    assert (j.verdict, failed(j)) == ("continue", ["used"])


def test_improvement_is_measured_against_the_target_set_at_the_start():
    # 10 hours to 7 hours is exactly 30 percent; 7.1 is 29 percent.
    assert verdict(bet(evidence=evidence(after=7))).verdict == "transfer"
    assert failed(verdict(bet(evidence=evidence(after=7.1)))) == ["works"]
    # Higher is better: 40 to 52 is up 30 percent.
    assert verdict(bet(better="higher", evidence=evidence(before=40, after=52))).verdict == "transfer"


def test_a_good_result_on_few_cases_is_not_proof_yet():
    j = verdict(bet(evidence=evidence(cases=29)))
    assert (j.verdict, failed(j)) == ("continue", ["works"])
    assert j.counted == pytest.approx(0.35)


def test_missing_evidence_never_passes():
    j = verdict(bet(evidence=evidence(owner_signed=None, active_users=None, after=None, on_gateway=None)))
    assert failed(j) == ["owner", "used", "works", "gateway"]


def test_the_second_extension_is_refused():
    b = bet(extension_used=True, evidence=evidence(cases=5))
    assert verdict(b).verdict == "stop"
    # Twice unproven counts for nothing, so a promise can never make it look like a gain.
    assert verdict(b).counted == 0


def test_a_measured_miss_counts_only_what_it_measured():
    # Improved 12 percent of a promised 30: two fifths of the benefit.
    j = verdict(bet(extension_used=True, evidence=evidence(after=8.8)))
    assert j.verdict == "stop"
    assert j.counted == pytest.approx(0.4)
    assert verdict(bet(extension_used=True, evidence=evidence(after=12))).counted == 0


def test_running_cost_at_full_use_has_a_ceiling():
    # 1,200k a year is 100k a month, and the ceiling is 20 percent of it.
    assert verdict(bet(uses_per_month=10_000, cost_per_use=2)).verdict == "transfer"
    j = verdict(bet(uses_per_month=10_000, cost_per_use=2.1))
    assert (j.verdict, failed(j)) == ("continue", ["pays"])
