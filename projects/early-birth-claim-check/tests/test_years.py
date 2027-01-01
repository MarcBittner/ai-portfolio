"""Ten of the 400 invented years, worked out again, must give what the project's file says."""

import json

import pytest

from birthcheck import years

SAVED = {(r["arm"], r["seed"]): r for r in json.loads(years.PATH.read_text())}
AGAIN = [(arm, start + i) for arm, start in years.STARTS.items() for i in (0, 41, 87, 133, 199)]


def test_the_file_holds_400_years_with_starts_other_than_the_page():
    from birthcheck import generator

    assert len(SAVED) == 400
    assert generator.PAGE_SEED not in {seed for _, seed in SAVED}
    assert all(r[how]["true"] == 0 for (arm, _), r in SAVED.items() if arm == "nothing"
               for how in ("signup", "first_talk", "third_talk"))


@pytest.mark.parametrize("arm,seed", AGAIN)
def test_a_year_worked_out_again_is_the_same(arm, seed):
    now, saved = years.one_year(arm, seed), SAVED[arm, seed]
    for how in ("signup", "first_talk", "third_talk"):
        assert now[how]["verdict"] == saved[how]["verdict"]
        for figure in ("diff", "low", "high", "true", "naive_diff"):
            assert now[how][figure] == pytest.approx(saved[how][figure], abs=0.05)
