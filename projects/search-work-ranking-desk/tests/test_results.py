import pytest

from rankdesk.models import Result
from rankdesk.results import measure

BASE = {"id": "S-1", "title": "t", "kind": "title", "expected": 100,
            "changed_before": [100, 104, 96, 100, 102, 98, 100, 100], "untouched_before": [1000] * 8,
            "brand_before": [50] * 8, "brand_after": [80] * 4}


def run(**kw):
    return measure(Result(**{**BASE, **kw}))


def test_growth_is_split_into_brand_market_and_work():
    out = run(changed_after=[130] * 4, untouched_after=[1100] * 4)
    assert (out["raw"], out["brand"], out["market"], out["work"]) == pytest.approx((240, 120, 40, 80))
    assert out["verdict"] == "worked" and out["monthly"] == pytest.approx(80)


def test_a_fall_smaller_than_the_market_is_a_win():
    out = run(changed_after=[95] * 4, untouched_after=[700] * 4, brand_before=[], brand_after=[])
    assert out["raw"] == pytest.approx(-20) and out["work"] == pytest.approx(100)
    assert out["verdict"] == "worked"


def test_a_small_change_is_not_called():
    out = run(changed_after=[106] * 4, untouched_after=[1000] * 4)
    assert out["verdict"] == "unclear" and out["work"] == pytest.approx(24)


def test_harm_is_named():
    assert run(changed_after=[60] * 4, untouched_after=[1000] * 4)["verdict"] == "hurt"


def test_fewer_than_four_weeks_cannot_be_counted():
    out = run(changed_after=[300] * 3, untouched_after=[1000] * 3, brand_after=[50] * 3, counted=True)
    assert out["verdict"] == "early" and not out["counts"]


@pytest.mark.parametrize("bad", [{"untouched_after": [1000]}, {"untouched_before": [0] * 8}, {"changed_before": [1]},
                                 {"brand_after": [1]}])
def test_unusable_numbers_are_explained(bad):
    out = run(**{"changed_after": [130] * 4, "untouched_after": [1100] * 4, **bad})
    assert out["verdict"] == "unusable" and out["note"] and not out["counts"]
