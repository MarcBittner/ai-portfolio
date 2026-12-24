import random
from pathlib import Path

import pytest

from drill.fix import changed, options
from drill.play import play
from drill.spec import parse
from tests.plain_worker import Run

SAMPLES = Path(__file__).parents[1] / "src" / "drill" / "sample"
LAUNCH, RECEIPT = ((SAMPLES / f"{n}.yaml").read_text() for n in ("launch", "receipt"))


def flow(*steps: str, top: str = "") -> str:
    return f"workflow: W\none: launch\ntries: 2\n{top}steps:\n" + "".join(f"  - {{{s}}}\n" for s in steps)


def found(text: str, faults: int) -> dict[tuple[str, str], int]:
    return {tuple(f.failure): f.faults for f in play(parse(text), faults).found}


HOLD = "id: hold, team: Budget, call: POST /holds, makes: hold"
KEYED = HOLD + ", idempotency_key: yes, cancel: DELETE /holds, cancel_by: key, early_cancel: remembered"
AD = "id: ad, team: Delivery, call: PUT /ads, makes: ad, idempotency_key: yes"


def test_without_faults_nothing_breaks():
    for text in (LAUNCH, RECEIPT):
        assert play(parse(text), 0).found == []


def test_a_lost_reply_without_a_key_makes_the_hold_twice():
    assert found(flow(HOLD), 1) == {("twice", "hold"): 1}


def test_a_key_closes_the_double_hold_but_not_the_hold_left_behind():
    # Worked by hand: hold made, reply lost twice, launch called off, nobody cancels.
    assert found(flow(HOLD + ", idempotency_key: yes"), 1) == {}
    assert found(flow(HOLD + ", idempotency_key: yes"), 2) == {("left", "hold"): 2}


def test_a_slow_call_after_the_cancel_leaves_a_hold_unless_the_cancel_is_remembered():
    top = "unanswered_step: cancel\n"
    text = flow(KEYED.replace("remembered", "ignored"), top=top)
    assert found(text, 2) == {("left", "hold"): 2}
    path = [a for a, _, _ in play(parse(text), 2).found[0].path]
    assert any(a == "slow-call" for a in path) and path.index("cancel") < path.index("late:0")
    assert found(flow(KEYED, top=top), 3) == {}


def test_a_release_by_amount_is_booked_twice_when_its_reply_is_lost():
    by_amount = HOLD + ", idempotency_key: yes, cancel: POST /releases, cancel_by: amount"
    assert found(flow(by_amount, AD), 2)[("over", "hold")] == 2
    assert ("over", "hold") not in found(flow(KEYED, AD), 3)


def test_a_model_asked_again_gives_two_teams_two_answers_unless_it_is_saved():
    decide = 'id: d, team: Model, call: POST /d, decision: ["10", "20"], save_answer: '
    steps = (HOLD + ", idempotency_key: yes, uses: d", AD + ", uses: d")
    assert ("mismatch", "d") in found(flow(decide + "no", *steps), 1)
    assert ("mismatch", "d") not in found(flow(decide + "yes", *steps), 3)


def test_after_shoppers_saw_it_the_launch_is_finished():
    steps = (KEYED, AD + ", public: yes, cancel: DELETE /ads, cancel_by: key", "id: bill, team: Billing, call: event x, makes: invoice, idempotency_key: yes")
    assert ("seen", "ad") in found(flow(*steps, top="unanswered_step: cancel\n"), 1)
    assert found(flow(*steps, top="unanswered_step: cancel\nafter_live: finish\n"), 3) == {}


def test_an_ad_that_goes_live_before_its_hold_is_bare_without_any_fault():
    text = flow(AD + ", needs: [hold]", KEYED)
    assert found(text, 0) == {("bare", "ad"): 0}


def _random_play(text: str, faults: int, runs: int) -> set[tuple[str, str]]:
    spec, rng, out = parse(text), random.Random(7), set()
    for _ in range(runs):
        out |= Run(spec, faults, rng).play()
    return out


@pytest.mark.parametrize("text", [LAUNCH, RECEIPT], ids=["launch", "receipt"])
@pytest.mark.parametrize("faults", [1, 2])
def test_a_plain_worker_with_random_faults_breaks_in_exactly_the_same_ways(text, faults):
    assert _random_play(text, faults, 20_000) == set(found(text, faults))


@pytest.mark.parametrize("text", [LAUNCH, RECEIPT], ids=["launch", "receipt"])
def test_the_search_and_the_plain_worker_agree_on_half_changed_contracts(text):
    rng = random.Random(3)
    every = options(parse(text))
    for _ in range(12):
        some = changed(text, [c for c in every if rng.random() < 0.6])
        assert _random_play(some, 2, 12_000) == set(found(some, 2)), some
