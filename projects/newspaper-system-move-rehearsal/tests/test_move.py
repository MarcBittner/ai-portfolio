import asyncio
import random

from movedesk.move import Move


def run(moved, systems, per_system=20, break_in=None):
    async def go():
        move = Move(set(moved), list(systems), per_system=per_system, phase_seconds=0)
        if break_in:
            move.on_phase = lambda phase: move.break_new() if phase == break_in else None
        async with move:
            await move.run()
            lost = await move.lost_subscribers()
        return move.snapshot(), lost

    return asyncio.run(go())


def test_the_shared_table_pair_moves_with_no_reader_seeing_an_error():
    result, lost = run({"mail"}, ["signin", "subscriptions"])
    assert result["outcome"] == "moved"
    assert result["errors"] == 0
    assert result["old"] > 0 and result["new"] > 0
    assert lost == []


def test_the_share_for_the_new_side_is_exact():
    result, _ = run(set(), ["pictures"])
    shares = {p["share"]: p for p in result["phases"] if p["share"] in (5, 25)}
    for share, phase in shares.items():
        assert phase["moving_new"] * 100 == share * (phase["moving_new"] + phase["moving_old"])


def test_moving_one_of_the_pair_alone_hits_the_paywall_and_goes_back():
    result, lost = run({"mail"}, ["subscriptions"])
    assert result["outcome"] == "went back"
    assert result["paywall"] > 0 and result["errors"] >= result["paywall"]
    assert result["last_phase_errors"] == 0
    assert lost == []


def test_the_other_half_alone_fails_the_same_way():
    result, lost = run({"mail"}, ["signin"])
    assert result["outcome"] == "went back"
    assert result["paywall"] > 0
    assert lost == []


def test_a_broken_new_copy_goes_back_by_itself():
    result, lost = run(set(), ["pictures"], break_in="25")
    assert result["outcome"] == "went back"
    assert result["errors"] > 0 and result["error_ms"] >= 0
    assert result["last_phase_errors"] == 0
    assert lost == []


def test_moving_before_its_turn_is_counted_not_invented():
    result, _ = run(set(), ["site"])
    assert result["outcome"] == "moved"
    assert result["errors"] == 0
    assert result["calls_across"] > 0


def test_a_reader_who_subscribes_during_a_move_exists_on_the_side_that_answers():
    rng = random.Random(7)
    for _ in range(50):
        pair = rng.choice([["signin", "subscriptions"], ["subscriptions"]])
        break_in = rng.choice([None, "5", "25", "100", "after"])
        result, lost = run({"mail"}, pair, per_system=4, break_in=break_in)
        assert result["subscribed"] > 0
        assert lost == [], (pair, break_in, result["outcome"])
