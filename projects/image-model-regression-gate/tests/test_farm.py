"""The toy model runs for real here; the numbers come out of the arithmetic."""

import numpy as np
import pytest

from seedgate import error_rates, farm, toy_model
from seedgate.farm import MAIN, Change

SAMPLE = Change(attention=True, cache=4, decode=True)


def test_same_code_on_both_sides_passes_and_the_pixels_agree():
    for cell in ("base:H100", "turbo:T4", "upscale:L4"):
        assert farm.run_to_verdict(cell, MAIN, 3.0).state == "pass"
        assert farm.golden_check(cell, MAIN) == 0


def test_half_precision_overflow_is_real_float16_behaviour():
    flat = np.full((1, 12), 0.5, np.float32)
    bright = flat.copy()
    bright[0, 0] = 1.03  # 1.03 * 250 = 257.5, squared 66306, above 65504
    assert np.isfinite(toy_model.decode(flat, 250, "fp16")[0]).all()
    pixels, used = toy_model.decode(bright, 250, "fp16")
    assert np.isnan(pixels).all()
    assert used[0] == pytest.approx(66306.25 / 65504, abs=1e-3)
    assert np.isfinite(toy_model.decode(bright, 250, "bf16")[0]).all()


def test_the_t4_is_blocked_although_the_golden_pictures_did_not_move():
    v = farm.measure("base:T4", SAMPLE, 8, 3.0)
    assert (v.state, v.reason, v.broken) == ("block", "range", 0)
    assert farm.golden_check("base:T4", SAMPLE) == 0
    assert farm.measure("base:H100", SAMPLE, 8, 3.0).range_used == 0  # bf16 there


def test_looking_further_finds_the_picture_the_block_was_about():
    seed = farm.find_break("base:T4", SAMPLE)
    assert seed == 280
    _, quality, broken, _ = farm.pictures("base:T4", SAMPLE, seed // 8)
    assert broken[seed % 8] and np.isnan(quality[seed % 8])


def test_step_cache_ruins_the_short_schedule_and_the_gate_finds_out():
    turbo = farm.run_to_verdict("turbo:H100", SAMPLE, 3.0)
    assert (turbo.state, turbo.reason) == ("block", "quality")
    assert farm.run_to_verdict("base:H100", SAMPLE, 3.0).state == "pass"


def test_a_moved_golden_picture_is_not_a_worse_one():
    assert farm.golden_check("upscale:H100", SAMPLE) > 0
    assert farm.run_to_verdict("upscale:H100", SAMPLE, 3.0).state == "pass"


def test_picture_time_by_hand():
    # turbo, 4 steps of 60 ms and 95 ms to decode; every 4th step is reused: 3 calls.
    assert farm.picture_ms("turbo:H100", MAIN) == pytest.approx(335)
    assert farm.picture_ms("turbo:H100", SAMPLE) == pytest.approx(3 * 60 * 0.9 + 95 * 0.55)
    assert farm.picture_ms("turbo:A100", MAIN) == pytest.approx(335 * 1.8)
    # 4.2 million pictures a day, 120.75 ms less each, at 2.60 dollars an hour
    assert farm.saved_per_day("turbo:H100", SAMPLE) == pytest.approx(4_200_000 * 120.75 / 3_600_000 * 2.6)


@pytest.mark.parametrize("cell", ["base:H100", "edit:H100", "upscale:H100", "poster:H100", "video:H100"])
def test_the_gate_is_rarely_wrong_on_the_spread_these_pairs_really_have(cell):
    old, new, _, _ = farm.scores(cell, SAMPLE, 128)
    losses = np.array(old) - np.array(new)
    harmless, on_limit, over, far = error_rates.replay(losses, 3.0, 21, [0, 3.0, 3.6, 6.0], runs=1000)
    assert harmless["pass"] > 0.98 and harmless["block"] == 0
    assert on_limit["pass"] < 0.20
    assert over["pass"] < 0.03
    assert far["pass"] == 0 and far["block"] > 0.8
