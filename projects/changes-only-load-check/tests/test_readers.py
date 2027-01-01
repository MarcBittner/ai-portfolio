import copy

import pytest

from changeload import compare, data, readers, run


def test_one_rule_on_the_readers_properties():
    row = {"plant": "River Plant", "stage": "shipped"}
    assert readers.may_see(readers.READERS["plant"], row)
    assert readers.may_see(readers.READERS["firm"], row)
    assert not readers.may_see(readers.READERS["finance"], row)
    assert not readers.may_see(readers.READERS["plant"], {**row, "plant": "Hill Plant"})


@pytest.mark.parametrize("name", list(data.NIGHTS))
@pytest.mark.parametrize("reader", list(readers.READERS))
def test_both_ways_are_equal_for_every_reader(name, reader):
    result = run.run_night(name, reader)
    assert result["equal"] and result["rows_equal"] and result["again_identical"]
    assert result["lines"] and all(line["same"] for line in result["lines"])


def test_a_plant_manager_gets_only_their_plant_and_no_load_counts():
    result = run.run_night("normal", "plant")
    assert {line["plant"] for line in result["lines"]} == {"River Plant"}
    assert result["load"] is None
    assert run.run_night("normal", "firm")["load"]["new"]["read"] == len(
        data.night("normal").changes
    )


@pytest.mark.parametrize("name", list(data.NIGHTS))
@pytest.mark.parametrize("reader", ["plant", "finance"])
def test_nothing_in_the_answer_depends_on_a_row_the_reader_may_not_see(name, reader):
    rule = readers.READERS[reader]
    before, night = data.before_rows(), data.night(name)
    seen = {r["order_id"] for r in before + night.changes if readers.may_see(rule, r)}
    hidden = [r for r in before if r["order_id"] not in seen]

    changed = copy.deepcopy(before)
    for row in changed:
        if row["order_id"] not in seen:
            row["pieces"] += 1000
    changed = [r for r in changed if r["order_id"] != hidden[0]["order_id"]]
    changed.append({**hidden[1], "order_id": 9999})
    changes = [c for c in night.changes if c["order_id"] in seen]
    changes.append(data.change(hidden[2], 9900, "update", pieces=1))
    changes[-1]["arrived"] = "05:00"

    assert run.run_night(name, reader, before, night) == run.run_night(
        name, reader, changed, data.Night(changes, night.focus)
    )


def test_a_differing_line_is_named_with_the_orders_behind_it():
    rows = data.before_rows()[:60]
    other = copy.deepcopy(rows)
    other[3]["pieces"] += 5
    lines = compare.compare(rows, other, rows)
    wrong = [line for line in lines if not line["same"]]
    assert [(w["plant"], w["month"]) for w in wrong] == [(rows[3]["plant"], rows[3]["month"])]
    assert [o["order_id"] for o in wrong[0]["orders"]] == [rows[3]["order_id"]]


@pytest.mark.parametrize("name", list(data.NIGHTS))
def test_each_night_says_what_happened_to_its_order(name):
    text = run.run_night(name, "firm")["why"]
    assert str(data.night(name).focus) in text
    assert "None" not in text
