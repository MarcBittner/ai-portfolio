import ast
import gzip
import json
from pathlib import Path

import pytest

from swapalarm import detector, replay, store

SRC = Path(replay.__file__).parent


@pytest.fixture(scope="module")
def db():
    return store.load()


@pytest.fixture(scope="module")
def ten(db):
    return replay.run(db, 2)


@pytest.fixture(scope="module")
def four(db):
    return replay.run(db, 5)


def test_a_day_the_alarm_misses_is_said_to_be_missed(ten):
    assert ten["alarm"] is None and ten["worse_kind"]["kind"] == "warranty" and ten["customers"] > 0
    row = next(r for r in ten["kinds"] if r["kind"] == "warranty")
    assert row["word"] == "Too few scores to tell" and row["hidden"] > 15


def test_warranty_gets_worse_and_the_overall_average_hardly_moves(four, db):
    assert four["alarm"]["kind"] == "warranty"
    averages = "avg(CASE WHEN t < 28800 THEN wrong END), avg(CASE WHEN t >= 28800 THEN wrong END)"
    before, after = db.execute(f"SELECT {averages} FROM served").fetchone()
    assert after - before < 0.04
    assert [r["word"] for r in four["kinds"]].count("Worse") == 1


def test_same_press_same_result(db, ten):
    assert replay.run(db, 2) == ten


def test_share_changes_which_answers_are_scored_and_nothing_else(db, ten, four):
    assert four["scored"] > ten["scored"]
    assert four["monitor"]["before"] == ten["monitor"]["before"]
    assert set(replay.scored_ids(db, 2)) < set(replay.scored_ids(db, 5))


def test_customers_counted_stop_at_the_change_back(four, ten):
    back = four["alarm"]["t"] + 600
    assert four["changed_back_at"] == back
    assert four["customers"] == len(four["customer_times"]) and max(four["customer_times"]) < back
    assert four["customers"] < ten["customers"]


def test_missing_scores_are_left_out_and_counted(ten, db):
    missing = db.execute("SELECT count(*) FROM served WHERE score_missing AND draw < 2").fetchone()[0]
    assert ten["missing"] > 0 and ten["missing"] <= missing
    assert db.execute("SELECT count(*) FROM served WHERE score_missing AND wrong IS NOT NULL").fetchone()[0] == 0


def test_cut_off_answers_are_counted_beside_errors(db, ten):
    cut = db.execute("SELECT count(*) FROM served WHERE finish = 'length' AND t >= 28800").fetchone()[0]
    assert cut > 0 and ten["monitor"]["after"]["cut_off"] == cut
    assert db.execute("SELECT count(*) FROM served WHERE finish = 'length' AND error IS NOT NULL").fetchone()[0] == 0


def test_cost_is_tokens_times_the_made_up_price(db, ten):
    total = 0.0
    for tin, tout in db.execute("SELECT score_in, score_out FROM served WHERE draw < 2 AND score_in IS NOT NULL"):
        total += tin * replay.SCORER_PRICE[0] / 1e6 + tout * replay.SCORER_PRICE[1] / 1e6
    assert ten["cost"]["answers"] == pytest.approx(total, abs=0.01)


def test_figures_on_the_page_equal_the_queries(db, four):
    for row in four["kinds"]:
        end = four["changed_back_at"] if row["word"] == "Worse" else 86400
        for key, low, high in (("before", 0, 28800), ("after", 28800, end)):
            n, wrong = db.execute(
                "SELECT count(*), sum(wrong) FROM served WHERE kind=? AND draw < 5 AND wrong IS NOT NULL AND t >= ? AND t < ?",
                (row["kind"], low, high),
            ).fetchone()
            assert (row[key]["scored"], row[key]["right"]) == (n, n - wrong)


def test_the_alarm_cannot_read_the_other_model_or_the_true_verdict(db, four, monkeypatch):
    def refuse(*_):
        raise AssertionError("read the answer key")

    monkeypatch.setattr(replay.truth, "load", refuse)
    monkeypatch.setattr(replay.store, "load_other_model", refuse)
    assert replay.alarms(db, 5).alarms == {"warranty": four["alarm"]["t"]}
    columns = {c[1] for c in db.execute("PRAGMA table_info(served)")}
    assert not {c for c in columns if "true" in c or "old" in c}
    imports = [n for n in ast.walk(ast.parse(Path(detector.__file__).read_text())) if isinstance(n, ast.Import | ast.ImportFrom)]
    assert {a.name for n in imports for a in n.names} <= {"math", "dataclass", "field", "deque"}


def test_limits_keep_the_promise_on_the_days_used_to_set_them():
    from swapalarm import days

    limits = json.loads((SRC / "data" / "limits.json").read_text())
    good = [d for d in days.load("set") if d.drop is None]
    assert len(good) == 50
    for per_20, setting in limits.items():
        usual = replay.usual_shares()
        cusum = sum(bool(detector.watch(d.scored(int(per_20)), usual, setting["cusum"]).alarms) for d in good)
        simple = sum(bool(detector.simple(d.scored(int(per_20)), usual, **setting["simple"])) for d in good)
        assert cusum <= len(good) // 30 and simple <= len(good) // 30


def test_trace_files_read_back():
    with gzip.open(SRC / "data" / "day.otlp.jsonl.gz", "rt") as f:
        first = json.loads(f.readlines()[1])
    spans = first["resourceSpans"][0]["scopeSpans"][0]["spans"]
    model = next(s for s in spans if s["name"].startswith("chat"))
    assert len(model["traceId"]) == 32 and len(model["spanId"]) == 16 and int(model["traceId"], 16)
    assert isinstance(model["startTimeUnixNano"], str)
    tokens = next(a for a in model["attributes"] if a["key"] == "gen_ai.usage.input_tokens")
    assert isinstance(tokens["value"]["intValue"], str)
    assert model["events"][0]["name"] == "gen_ai.evaluation.result"


def test_every_standard_name_is_on_the_saved_list():
    saved = set(json.loads((Path(__file__).parent / "genai_names.json").read_text()))
    used = set()
    for name in ("day.otlp.jsonl.gz", "old_model.otlp.jsonl.gz"):
        with gzip.open(SRC / "data" / name, "rt") as f:
            for line in f:
                for resource in json.loads(line)["resourceSpans"]:
                    for scope in resource["scopeSpans"]:
                        for span in scope["spans"]:
                            parts = [span, *span.get("events", [])]
                            used |= {e["name"] for e in span.get("events", [])}
                            used |= {a["key"] for p in parts for a in p.get("attributes", [])}
    assert {u for u in used if not u.startswith("support.")} <= saved
