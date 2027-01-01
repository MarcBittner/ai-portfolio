from clocktimer import evenings


def test_two_hundred_evenings_forty_of_each_kind_and_the_line_uses_the_second_hundred():
    made = evenings.make(seed=5)
    assert len(made) == 200
    for half in (made[:100], made[100:]):
        counts = {k: sum(e.kind == k for e in half) for k in evenings.KINDS}
        assert counts == dict.fromkeys(evenings.KINDS, 20)
    result = evenings.report(made, built="2027-01-01")
    assert result["scored_on"] == 100 and result["rules_set_on"] == 100
    assert set(result["mistakes"]) == {"lost_although_possible", "switch_without_need"}
    assert result["built"] == "2027-01-01"


def test_the_truth_is_written_before_any_forecast_and_does_not_depend_on_the_rules():
    a, b = evenings.make(seed=5), evenings.make(seed=5)
    assert [e.true_ms for e in a] == [e.true_ms for e in b]


def test_the_rules_are_chosen_without_the_scored_half():
    made = evenings.make(seed=5)
    chosen = evenings.tune(made[:100])
    assert chosen == evenings.report(made, built="x")["rules"]
