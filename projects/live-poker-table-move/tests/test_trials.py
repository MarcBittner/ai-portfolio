from tablemove import trials


def test_our_move_loses_nothing_under_any_trouble():
    for trouble in trials.TROUBLES:
        for seed in range(12):
            one = trials.one(trouble, "move", seed)
            assert (one["hands_lost"], one["chips_off"], one["clicks_wrong"]) == (0, 0, 0), (trouble, seed)
            assert one["changed"] is False and one["faults"] == []
    assert trials.one("wake", "move", 0)["late_refused"] >= 1
    assert trials.one("resend", "move", 0)["resent"] == 1


def test_the_usual_way_cancels_a_hand_that_outlasts_its_wait_and_returns_the_chips():
    rows = [trials.one("none", 30, seed) for seed in range(60)]
    assert 0 < sum(r["hands_lost"] for r in rows) < 60
    assert all(r["chips_off"] == 0 and r["clicks_wrong"] == 0 and r["faults"] == [] for r in rows)
    long_wait = [trials.one("none", 120, seed) for seed in range(60)]
    assert sum(r["hands_lost"] for r in long_wait) < sum(r["hands_lost"] for r in rows)


def test_the_saved_count_is_200_moves_per_trouble_and_repeats():
    saved = trials.saved()
    assert set(saved["rows"]) == set(trials.TROUBLES)
    assert all(row["moves"] == 200 for row in saved["rows"].values())
    again = trials.summarise("mid_click", seeds=range(200))
    assert again == saved["rows"]["mid_click"]


def test_the_page_starts_with_the_choice_that_did_best_in_the_saved_count():
    saved = trials.saved()
    assert saved["best"] == min(saved["choices"], key=lambda c: saved["choices"][c]["slow_clicks"])
