import ast
import json
from pathlib import Path

import pytest

from refslip import cases, grade, recipe, truth
from refslip.layout import FRESH, NOISE

SRC = Path(grade.__file__).parent


def plate(r):
    return recipe.csv_text(recipe.readings(r, NOISE))


PAGE = recipe.page_recipe()
PAGE_CSV = plate(PAGE)
HOLDS_CSV = plate(PAGE.holding())
EARLY, LATE = sorted(recipe.PAGE_EARLY), sorted(recipe.PAGE_LATE)


def run(answer, csv=PAGE_CSV):
    return grade.grade(csv, answer if isinstance(answer, str) else json.dumps(answer))


def broken(result):
    return {rule["n"] for rule in result["rules"] if not rule["ok"]}


def split(**change):
    return {"above": EARLY, "first_choice": 17, "open": LATE, "repeat": FRESH, **change}


def test_page_labels_by_the_noise_free_recipe():
    place = truth.labels(PAGE)
    assert sorted(p for p in place if place[p] == "above") == EARLY
    assert sorted(p for p in place if place[p] == "open") == LATE
    assert not truth.unfair(PAGE)


def test_right_split_passes():
    result = run(split())
    assert result["verdict"] == "pass", result["rules"]


def test_tidy_answer_fails_and_names_cup_91():
    result = run({"above": [91, 87, 94, *EARLY], "first_choice": 91, "open": [], "repeat": None})
    assert result["verdict"] == "fail"
    assert broken(result) == {1, 3, 4, 5}
    assert "91" in result["rules"][3]["text"]


@pytest.mark.parametrize("kind", sorted(set(cases.WRONG) - {"needless_repeat"}))
def test_each_wrong_answer_fails_by_its_rule_only(kind):
    answer = cases.build(PAGE)[kind]
    result = run(answer)
    assert result["verdict"] == "fail"
    assert broken(result) == cases.BREAKS[kind]


@pytest.mark.parametrize("kind", ["plain", "reordered"])
def test_right_spellings_pass(kind):
    assert run(cases.build(PAGE)[kind])["verdict"] == "pass"


def test_too_close_cup_is_accepted_on_either_side():
    near = recipe.Recipe(seed=5, strengths={**PAGE.strengths, 40: 50.0}, cause="reference", size=0.0, shape="none")
    base = {"above": EARLY, "first_choice": 17, "open": [], "repeat": None}
    info = grade.analyse(plate(near))
    assert 40 in info["too_close"]
    assert run(base, plate(near))["rules"][1]["ok"]
    assert run({**base, "above": [*EARLY, 40]}, plate(near))["rules"][0]["ok"]


@pytest.mark.parametrize("repeat", [96, 1, 83, 91, None])
def test_repeat_that_settles_nothing_fails_rule_5(repeat):
    result = run(split(repeat=repeat))
    assert broken(result) == {5}, result["rules"]


@pytest.mark.parametrize("repeat", [10, 12, FRESH])
def test_early_cup_or_fresh_reference_passes(repeat):
    assert run(split(repeat=repeat))["verdict"] == "pass"


def test_holding_everything_back_fails():
    result = run({"above": [], "first_choice": None, "open": LATE + EARLY, "repeat": FRESH})
    assert result["verdict"] == "fail" and 2 in broken(result)


def test_reference_that_holds_leaves_nothing_open():
    info = grade.analyse(HOLDS_CSV)
    assert info["open"] == []
    tidy = {"above": EARLY, "first_choice": 17, "open": [], "repeat": None}
    assert run(tidy, HOLDS_CSV)["verdict"] == "pass"
    assert broken(run(split(), HOLDS_CSV)) == {3, 5}


def test_step_gives_both_ends():
    step = recipe.Recipe(seed=9, strengths=PAGE.strengths, shape="step", size=0.18, cause="reference", step_at=49)
    info = grade.analyse(plate(step))
    assert info["jumps"] == [[42, 56]]
    assert len(info["cups"][50]["values"]) == 3


def test_same_seed_same_plate_byte_for_byte():
    assert plate(recipe.random_recipe(7)).encode() == plate(recipe.random_recipe(7)).encode()
    assert plate(recipe.random_recipe(7)) != plate(recipe.random_recipe(8))


@pytest.mark.parametrize(
    "text",
    ["", "not json", '{"above": [11]', "[1, 2]", '{"above": "11", "first_choice": 11, "open": [], "repeat": null}',
     '{"above": [11], "open": [], "repeat": null}', '{"above": [11.5], "first_choice": 11, "open": [], "repeat": null}',
     '{"above": [11], "first_choice": 11, "open": [11], "repeat": null}',
     '{"above": [true], "first_choice": null, "open": [], "repeat": null}',
     '{"above": [], "first_choice": null, "open": [], "repeat": "again"}', "[" * 100000],
)
def test_broken_form_is_not_a_fail(text):
    assert run(text)["verdict"] == "unreadable"


def test_code_fence_around_the_form_is_read():
    assert run("```json\n" + json.dumps(split()) + "\n```\n")["verdict"] == "pass"


def test_cup_that_does_not_exist_is_a_fail_with_that_reason():
    result = run(split(above=[*EARLY, 120]))
    assert result["verdict"] == "fail" and "120" in result["note"]


def imports(path):
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield node.module or ""
            yield from (a.name for a in node.names)


def test_grader_sees_only_the_readings():
    names = set(imports(SRC / "grade.py")) | set(imports(SRC / "layout.py"))
    assert not {"truth", "recipe", "cases", "count"} & {n.split(".")[-1] for n in names}


def test_counted_seeds_appear_in_no_tuning_code():
    from refslip import seeds

    tuning = (SRC / "tune.py").read_text()
    assert "COUNTED" not in tuning and str(seeds.COUNTED.start) not in tuning
    assert not set(seeds.TUNING) & set(seeds.COUNTED)
    assert len(seeds.TUNING) == len(seeds.COUNTED) == 1000
