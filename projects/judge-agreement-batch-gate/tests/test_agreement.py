import pytest

from agreegate import agreement

# Worked example "C" of Krippendorff, "Computing Krippendorff's Alpha-Reliability":
# four observers, twelve units, some values missing. The paper gives nominal 0.743 and ordinal 0.815.
# https://www.asc.upenn.edu/sites/default/files/2021-03/Computing%20Krippendorff%27s%20Alpha-Reliability.pdf
_ = None
OBSERVERS = [
    [1, 2, 3, 3, 2, 1, 4, 1, 2, _, _, _],
    [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, _, 3],
    [_, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, _],
    [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, _],
]
UNITS = [[v for v in unit if v is not None] for unit in zip(*OBSERVERS)]


@pytest.mark.parametrize("level,published", [("nominal", 0.743), ("ordinal", 0.815)])
def test_matches_the_published_worked_example(level, published):
    assert agreement.alpha(UNITS, level=level, domain=[1, 2, 3, 4, 5]) == pytest.approx(published, abs=0.0005)


def test_gap_is_the_average_distance_between_two_judges():
    assert agreement.gap([3, 3, 3]) == 0
    assert agreement.gap([-3, 3]) == 6
    assert agreement.gap([1, 1, -1]) == pytest.approx(4 / 3)


def test_the_batch_has_sixty_comparisons_with_three_judges_or_more():
    batch = agreement.load_batch()
    assert len(batch) == 60
    for item in batch:
        assert len(item["judges"]) >= 3
        assert all(j["choice"] in (-3, -2, -1, 1, 2, 3) and j["reason"] for j in item["judges"])
