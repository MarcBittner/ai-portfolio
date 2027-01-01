"""The 60 hand-answered requests."""
from teamonboard.count import count_cases
from teamonboard.world import load_cases, load_world


def test_there_are_sixty_cases_with_every_kind_of_answer():
    cases = load_cases()
    assert len(cases) == 60
    assert {c.expect for c in cases} == {"on", "privacy", "security", "owner", "ask"}


def test_every_case_gets_its_hand_answer():
    result = count_cases(load_world(), load_cases())
    wrong = [(r["id"], r["expect"], r["got"]) for r in result["cases"] if r["expect"] != r["got"]]
    assert not wrong
    assert result["let_through"] == 0 and result["held_without_need"] == 0


def test_the_count_splits_what_the_request_itself_could_not_show():
    result = count_cases(load_world(), load_cases())
    assert 0 < result["only_after_adding_up"] < result["rightly_held"]
    hidden = [r for r in result["cases"] if r["hidden"]]
    assert len(hidden) == result["only_after_adding_up"]
    assert all(r["expect"] in ("privacy", "security") for r in hidden)
