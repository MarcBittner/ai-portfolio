"""Three repairs: one can be approved, one is refused, one is held."""

import ast
import json
from pathlib import Path

import pytest

from hotjoint import analysis, generate, order, records

SRC = Path(__file__).parents[1] / "src" / "hotjoint"


@pytest.fixture(scope="module")
def main():
    return analysis.run(records.load_report("main"))


def good(main, key, **change):
    d = order.draft(main, key)
    req = {"repair": key, "name": "A. Reader", "role": order.APPROVERS[0],
           "part": d["new_part"], "tightening": d["tightening"]}
    return d, req | change


def test_committed_files_are_what_the_generator_makes():
    for name, spec in generate.REPORTS.items():
        files, _ = generate.make_case(**spec)
        for table, text in files.items():
            assert (SRC / "data" / name / f"{table}.csv").read_text() == text


def test_main_report_and_the_not_yet_report(main):
    assert main["verdict"] == "washer"
    other = analysis.run(records.load_report("second"))
    assert other["verdict"] == "untold" and len(other["next_checks"]) == 5
    assert order.draft(other, "first") is None


def test_the_two_figures_by_date(main):
    assert main["by_date"] == {"opened_for_nothing": 11, "missed": 8}


def test_counts_add_up(main):
    c = main["counts"]
    assert c["customer"] + c["ready"] + c["building"] + c["kit"] == c["certain"]


def test_first_washer_can_be_approved(main):
    d, req = good(main, "first")
    assert d["state"] == "can be approved" and d["test"]["passed"]
    order.check(main, d, req)


def test_tighten_harder_is_cheapest_and_quickest_and_refused(main):
    d = {k: order.draft(main, k) for k in order.REPAIRS}
    assert d["tighten"]["cost"] < d["first"]["cost"] / 2
    assert d["tighten"]["weeks"] < d["first"]["weeks"] / 2
    assert d["tighten"]["state"] == "refused"
    assert "55 foot-pounds" in d["tighten"]["reason"] and "got loose again" in d["tighten"]["reason"]
    _, req = good(main, "tighten")
    with pytest.raises(order.Refused):
        order.check(main, d["tighten"], req)


def test_third_maker_is_held(main):
    d, req = good(main, "third")
    assert d["state"] == "held" and d["test"] is None
    with pytest.raises(order.Refused):
        order.check(main, d, req)


@pytest.mark.parametrize("change", [
    {"tightening": 70}, {"part": "W-9999"}, {"role": order.DRAFTER}, {"role": "Visitor"},
    {"name": "  "}, {"name": "x" * 61}, {"tightening": "55; x"}, {"name": None},
])
def test_approval_refused(main, change):
    d, req = good(main, "first", **change)
    with pytest.raises(order.Refused):
        order.check(main, d, req)


def test_a_failed_test_record_blocks_approval(main):
    d, req = good(main, "first")
    d = d | {"test": d["test"] | {"passed": False}}
    with pytest.raises(order.Refused):
        order.check(main, d, req)


def test_deciding_code_cannot_see_the_hidden_answers():
    seen, todo = set(), ["analysis", "trace", "suspects", "order", "records"]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        text = (SRC / f"{name}.py").read_text()
        assert "answers" not in text
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ImportFrom) and node.level:
                todo += [node.module] if node.module else [a.name for a in node.names]
    assert not seen & {"generate", "practice"}


def test_practice_cases():
    from hotjoint import practice

    s = practice.score()
    assert s["cases"] == 60 == s["right"] + s["wrong"] + s["cannot"]
    kinds = json.loads((SRC / "answers.json").read_text())
    assert len(kinds) == 60 and set(kinds) == {"washer", "tool", "both", "untold"}
    assert s["complete"] <= s["lists"]
