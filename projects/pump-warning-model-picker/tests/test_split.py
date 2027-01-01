import csv
import json

from pumppick import data


def _weeks(part):
    return {(int(p), int(d) // 7) for p, d in zip(part.pump, part.day)}


def test_no_pump_week_stands_on_two_sides():
    parts = data.split(data.features(data.readings()))
    names = ["train", "threshold", "test"]
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            assert not _weeks(parts[a]) & _weeks(parts[b])
            assert not set(parts[a].pump) & set(parts[b].pump)
    assert parts["train"].day.max() < parts["threshold"].day.min()
    assert parts["threshold"].day.max() < parts["test"].day.min()


def test_the_reading_written_after_a_failure_is_in_the_file_and_not_in_the_model(built):
    with open(built / "readings.csv") as f:
        header = next(csv.reader(f))
    assert data.AFTER_THE_FACT in header
    assert not any(data.AFTER_THE_FACT in name for name in data.FEATURES)
    meta = json.loads((built / "results.json").read_text())
    assert data.AFTER_THE_FACT not in meta["features"]


def test_changing_the_after_the_fact_reading_changes_no_input():
    rows = data.readings()
    before = data.features(rows).x
    rows[data.AFTER_THE_FACT] = rows[data.AFTER_THE_FACT] * 0 + 7
    assert (data.features(rows).x == before).all()


def test_inputs_use_no_later_day():
    rows = data.readings()
    full = data.features(rows)
    cut = {k: v[rows["day"] <= 400] for k, v in rows.items()}
    short = data.features(cut)
    keep = full.day <= 400
    assert (full.x[keep] == short.x).all()


def test_same_seed_same_readings():
    a, b = data.readings(), data.readings()
    assert all((a[k] == b[k]).all() for k in a)
    assert len(set(a["pump"])) == 40
    assert a["day"].max() == 729
