import numpy as np
import pytest

from enginegate import data, runner
from enginegate.builds import BUILDS, SEED, Worker, draw_by_chunk, joint_interval, point_estimate, reference


def tiny() -> data.Test:
    # after = 10 + 0.5 x before, and the video adds 4 (group A) or 8 (group B) without noise.
    rows = ["content,weight,before,after,area"]
    for area, lift, weight in (("A", 4, 1), ("B", 8, 3)):
        for before in range(0, 80, 4):
            rows.append(f"control,{weight},{before},{10 + before / 2},{area}")
            rows.append(f"film,{weight},{before},{10 + before / 2 + lift},{area}")
    return data.read("\n".join(rows))


@pytest.mark.parametrize("build", ["production", "batch"])
def test_lift_by_hand(build):
    test = tiny()
    assert test.groups == ["Everyone", "A", "B"]
    # Everyone: B counts three times as much, so (4 x 1 + 8 x 3) / 4 = 7.
    np.testing.assert_allclose(point_estimate(test, BUILDS[build]), [7, 4, 8], atol=1e-9)


def test_joint_interval_by_hand():
    draws = np.array([[-1.0, 0.0], [1.0, 0.0], [0.0, -2.0], [0.0, 2.0]])
    # Standard errors are sqrt(2/3) and sqrt(8/3). The largest standardised error of each draw is sqrt(3/2).
    low, high = joint_interval(np.zeros(2), draws)
    np.testing.assert_allclose(high, [1, 2])
    np.testing.assert_allclose(low, [-1, -2])


def test_builds_agree_with_the_notebook_draw_by_draw(sample):
    draws = draw_by_chunk(Worker(SEED), 3, len(sample.video))[:8]
    truth = reference(sample, draws)
    for name in ("production", "batch"):
        assert np.abs(BUILDS[name].solve(sample, draws) - truth).max() < 1e-9
    assert np.abs(BUILDS["small"].solve(sample, draws) - truth).max() > 0.1


def test_planted_effects_are_found_and_uncorrected_calls_are_more(sample):
    result = runner.run_here(sample, BUILDS["production"])
    calls = {(c["group"], c["video"]): c["call"] for c in runner.cells(sample, result)}
    assert calls["Everyone", "Nurse to camera"] == "raises"
    assert calls["55+", "Shop owner"] == "raises"
    assert all(call == "unclear" for (_, video), call in calls.items() if video in ("Price on screen", "Town hall clip"))
    assert runner.uncorrected(sample) == 14 > sum(call != "unclear" for call in calls.values()) == 10
