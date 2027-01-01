import dataclasses
import importlib.util
import json
from pathlib import Path

import pytest

from trendshelf import past, rules

TUNE = Path(__file__).resolve().parents[1] / "tools" / "tune.py"


@pytest.fixture(scope="module")
def trends():
    return past.load()


@pytest.fixture(scope="module")
def views(trends):
    return past.measured(trends)


def test_160_past_trends_half_to_set_and_half_to_count(trends):
    kinds = [t["kind"] for t in trends.values()]
    assert len(trends) == 160 and kinds.count("sold") == 45
    assert [t["half"] for t in trends.values()].count("set") == 80


def test_the_saved_limits_come_from_the_set_half_alone(trends, views):
    spec = importlib.util.spec_from_file_location("tune", TUNE)
    tune = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tune)
    only_set = {k: t for k, t in trends.items() if t["half"] == "set"}
    saved = json.loads((past.DATA / "limits.json").read_text())
    assert dataclasses.asdict(tune.tune(only_set, views)) == saved


def test_the_replay_reads_only_what_had_arrived(trends, views):
    tid, t = next(iter(trends.items()))
    later = {k: [dict(r) for r in t[k]] for k in ("posts", "search", "sales")}
    for row in later["posts"][31:]:
        row["people"] = 10**6
    for row in later["sales"][31:]:
        row["units"] = 10**6
    changed = dict(t, **later)
    for i in range(12, 31):
        assert past.measured_in_week(changed, i) == views[tid][i - 12]
    # Sales arrive ten days after their week ends, so the newest week is never among them.
    assert views[tid][0]["sales_to"] < views[tid][0]["posts_to"]


def test_both_mistakes_are_counted_and_waiting_for_sales_is_surer(trends, views):
    limits = rules.Limits(**json.loads((past.DATA / "limits.json").read_text()))
    one, three = (past.count(trends, views, n, limits, "count", 24) for n in (1, 3))
    for k in (one, three):
        assert k["past"] == 80 and k["found"] + k["missed"] == k["sold"]
    assert three["wrong"] < one["wrong"] and three["found"] < one["found"]
