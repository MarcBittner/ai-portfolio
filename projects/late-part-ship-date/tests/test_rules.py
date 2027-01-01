import json
from pathlib import Path

import second_program

from lateship import mornings, rules

DATA = Path(__file__).parents[1] / "src" / "lateship" / "data"


def example(late):
    return {
        "robots": 8, "motors_in": 3, "drawing": "C", "assembly_days": 2, "test_days": 1,
        "bench_free_from": [0, 0], "stand_closed": [], "planned_supply_day": 5, "late_days": late,
        "promised_day": 15, "po_unit_price": 640,
        "offers": [
            {"key": "air", "kind": "air", "pieces": 2, "drawing": "C", "day": 6, "extra_per_piece": 190,
             "valid_until": 4},
            {"key": "K", "kind": "maker", "pieces": 5, "drawing": "C", "day": 5, "unit_price": 868,
             "new_maker": True, "valid_until": 4},
            {"key": "L", "kind": "maker", "pieces": 5, "drawing": "C", "day": 8, "unit_price": 688,
             "new_maker": True, "valid_until": 9},
            {"key": "M", "kind": "maker", "pieces": 5, "drawing": "B", "day": 3, "unit_price": 610,
             "new_maker": True, "valid_until": 9},
        ],
    }


def test_the_right_offer_changes_with_how_late_the_part_is():
    got = {late: rules.evaluate(example(late)) for late in (2, 5, 10)}
    ready = {late: [r["offers"][k]["ready"] for k in ("wait", "air", "K", "L")] for late, r in got.items()}
    assert ready == {2: [14, 13, 14, 17], 5: [17, 15, 14, 17], 10: [22, 20, 14, 17]}
    assert [got[late]["right"] for late in (2, 5, 10)] == ["wait", "air", "K"]
    assert [got[5]["offers"][k]["extra"] for k in ("wait", "air", "K", "L")] == [0, 380, 1140, 240]


def test_a_new_maker_is_only_usable_after_the_first_piece_is_measured():
    case = example(5)
    assert rules.evaluate(case)["offers"]["L"]["ready"] == 17
    case["offers"][2]["new_maker"] = False
    assert rules.evaluate(case)["offers"]["L"]["ready"] == 15


def test_the_old_drawing_is_never_offered_even_when_cheapest_and_fastest():
    result = rules.evaluate(example(10))
    assert result["offers"]["M"]["usable"] is False
    assert "drawing B" in result["offers"]["M"]["why"]


def test_expired_short_and_unclear_quotes_are_not_used():
    for change in ({"valid_until": -1}, {"pieces": 4}, {"unit_price": None}):
        case = example(10)
        case["offers"][1].update(change)
        assert rules.evaluate(case)["offers"]["K"]["usable"] is False


def test_when_nothing_keeps_the_date_the_earliest_true_day_is_given():
    case = example(10)
    case["promised_day"] = 12
    result = rules.evaluate(case)
    assert (result["keeps"], result["right"], result["ready"]) == (False, "K", 14)


def test_all_sixty_mornings_match_the_second_program():
    score = mornings.score()
    assert score["total"] == 60
    assert score["right"] == 60, score["wrong"]


def test_the_committed_answers_are_what_the_second_program_says():
    cases = json.loads((DATA / "mornings.json").read_text())
    answers = json.loads((DATA / "answers.json").read_text())
    assert [second_program.answer(c) for c in cases] == answers
    kinds = [a["right"] if a["keeps"] else "none" for a in answers]
    assert kinds.count("wait") >= 15 and kinds.count("air") >= 15 and kinds.count("none") >= 8
    assert sum(k in ("K", "L", "M") for k in kinds) >= 15
    assert sum(any(not o["usable"] for o in a["offers"].values()) for a in answers) >= 7
