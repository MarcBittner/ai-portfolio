"""The hard rule: one run through the queues, checking time counted, and honest answers."""

import ast
import csv
from pathlib import Path

from collection import estimate, verdict
from collection.model import Params

SRC = Path(__file__).resolve().parents[1] / "src" / "collection"


def test_method_cannot_read_the_truth():
    for name in ("estimate.py", "verdict.py", "engine.py", "model.py", "api.py"):
        tree = ast.parse((SRC / name).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import | ast.ImportFrom):
                text = ast.dump(node)
                assert "generate" not in text and "forty_build" not in text, name


def test_estimate_reads_only_the_record():
    with (SRC / "data" / "last_season.csv").open() as f:
        rows = list(csv.DictReader(f))
    p = estimate.params_from_record(rows)
    assert p.people["tech_designer"][0] == 2
    assert len(p.arrivals) == 48


def brand(**over):
    base = dict(
        people={"designer": (3, 6.0), "head_design": (1, 4.0), "tech_designer": (2, 6.0), "content": (2, 7.0),
                "head_merch": (1, 3.0), "head_sales": (1, 3.0), "sales_coord": (1, 6.0)},
        work={"mood": {"designer": 3}, "concept": {"designer": 7}, "review": {"head_design": 1},
              "tech": {"tech_designer": 8}, "fit": {"head_design": 1, "tech_designer": 1.5, "head_merch": 1,
                                                    "head_sales": 1},
              "pictures": {"content": 9, "head_design": 0.5}, "linesheet": {"sales_coord": 2}},
        factory_days=15, factory_spread=0.2, back={"review": 0.2, "fit": 0.3},
        arrivals=[(i // 8) * 5 for i in range(48)], noise=0.25)
    base.update(over)
    return Params(**base)


def test_checking_time_is_taken_off_the_hours():
    out = verdict.run(brand(), plays=20)
    assert 0 < out["choices"]["pictures"]["hours_back"] < 48 * 9 * 0.7


def test_faster_drawing_can_leave_fewer_styles_ready():
    slow_head = brand(people={**brand().people, "head_design": (1, 2.6)},
                      work={**brand().work, "review": {"head_design": 1.6}})
    out = verdict.run(slow_head, plays=40)
    assert out["choices"]["concept"]["ready"] < out["before"]["ready"] - 1
    assert out["choices"]["concept"]["repair_ready"] > out["choices"]["concept"]["ready"]


def test_factory_sets_the_pace():
    out = verdict.run(brand(factory_days=45), plays=40)
    assert out["answer"]["kind"] == "none"
    assert out["answer"]["reason"] == "factory"


def test_too_close_and_clear_answers_follow_fixed_margins():
    assert verdict.decide(30, {"concept": 30, "tech": 36, "pictures": 35, "linesheet": 30})["kind"] == "close"
    assert verdict.decide(30, {"concept": 30, "tech": 36, "pictures": 31, "linesheet": 30})["step"] == "tech"
    assert verdict.decide(30, {"concept": 28, "tech": 31, "pictures": 31, "linesheet": 30})["kind"] == "none"
