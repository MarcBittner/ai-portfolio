import pytest

from agent_evals.suite import BY_ID, TASKS, check, first_number
from agent_evals.tools import DESCRIPTIONS, TOOL_NAMES, exec_tool


@pytest.mark.parametrize("name,args,expected", [
    ("calculator", {"expression": "17*23"}, "391"),
    ("calculator", {"expression": "2^10"}, "1024"),
    ("convert", {"value": 5, "from_unit": "km", "to_unit": "mi"}, "3.106856 mi"),
    ("convert", {"value": 100, "from_unit": "f", "to_unit": "c"}, "37.7778 c"),
    ("date_diff", {"start": "2024-01-01", "end": "2024-03-01"}, "60"),
    ("search", {"query": "Tower Arden height"}, "Tower Arden is 324 meters tall."),
])
def test_tools_hand_values(name, args, expected):
    assert exec_tool(name, args) == (expected, True)


@pytest.mark.parametrize("name,args", [
    ("calculator", {"expression": "__import__('os')"}),
    ("calculator", {"expression": "1/0"}),
    ("calculator", {"expression": "9**9**9"}),
    ("convert", {"value": 1, "from_unit": "m", "to_unit": "kg"}),
    ("date_diff", {"start": "yesterday", "end": "today"}),
    ("calculator", {}),
    ("calculator", {"expression": "1", "extra": 2}),
    ("nope", {}),
    ("calculator", "1+1"),
])
def test_tools_reject_bad_input_without_raising(name, args):
    obs, ok = exec_tool(name, args)
    assert ok is False and obs.startswith("error:")


def test_search_no_match():
    assert exec_tool("search", {"query": "capital Atlantis"})[0].startswith("No matching")


def test_both_description_styles_cover_every_tool():
    for style in ("terse", "rich"):
        assert set(DESCRIPTIONS[style]) == set(TOOL_NAMES)
    assert all(len(DESCRIPTIONS["rich"][n]) > 3 * len(DESCRIPTIONS["terse"][n])
               for n in TOOL_NAMES)


def test_suite_has_thirty_unique_tasks():
    assert len(TASKS) == 30 and len(BY_ID) == 30


def test_every_gold_path_passes_its_own_checker():
    for t in TASKS:
        assert check(t, t.final), t.id


def test_checker_rejects_wrong_and_empty_answers():
    t = BY_ID["t01"]
    assert check(t, "391") and check(t, "The answer is 391.")
    assert not check(t, "") and not check(t, "392") and not check(t, "no number")
    assert check(BY_ID["t19"], "No matching entry in the knowledge base.")
    assert not check(BY_ID["t19"], "Atlantis City")


def test_known_gold_observations():
    assert BY_ID["t20"].final == "1062.992126 ft"
    assert BY_ID["t23"].final == "902"
    assert BY_ID["t25"].final == "44.092488 lb"
    assert len(BY_ID["t25"].gold) == 3


def test_first_number():
    assert first_number("about -3.5 units") == -3.5
    assert first_number("none") is None
