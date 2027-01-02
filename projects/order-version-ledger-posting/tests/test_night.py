import json

import pytest

from orderpost import count, db, night, secondbook, usual

RULES = [None, 12, 24]


@pytest.mark.parametrize("factor", RULES)
def test_the_counts_add_up_to_twelve(factor):
    assert sum(night.result(factor)["counts"].values()) == 12


def test_without_a_rule_both_versions_of_1007_wait_and_the_ledger_is_short_by_that_order():
    r = night.result()
    assert r["sentence"] == ("7 posted, 1 entered but not shipped yet, 1 repeat ignored, 1 older version ignored,"
                             " 2 wait for a rule.")
    assert [(x["order"], x["state"]) for x in r["rows"][:2]] == [("SO-1007", "waiting")] * 2
    assert [x["gap"] for x in r["tie"]] == [-48000, -120, -1]


def test_twelve_bottles_tie_all_three_rows():
    r = night.result(12)
    assert r["counts"] == {"posted": 8, "entered": 1, "repeat": 1, "older": 2}
    assert all(x["ok"] for x in r["tie"])


def test_twenty_four_bottles_tie_the_money_but_not_the_stock():
    r = night.result(24)
    assert [x["ok"] for x in r["tie"]] == [True, False, True]
    assert r["tie_sentence"] == "The money adds up, the stock does not: 120 bottles too many. Check the rule."


def test_the_ledger_equals_the_second_program_to_the_cent_and_the_unit():
    wanted = secondbook.expected([d["body"] for d in night.deliveries()], 12)
    assert count.ledger(night.post_night(12)) == wanted and len(wanted) == 7


def test_the_second_program_shares_no_code():
    source = (db.HERE / "secondbook.py").read_text()
    assert "from ." not in source and "orderpost" not in source


def test_every_shuffled_delivery_ends_right_and_the_kept_file_is_what_comes_out():
    result = count.count("first")
    assert result["ours"] == result["deliveries"] == 200
    assert result["stops"] >= 20
    assert result == json.loads((db.DATA / "count_result.json").read_text())


def test_the_usual_way_is_right_when_versions_come_in_order():
    deliveries = sorted(night.deliveries(), key=lambda d: (d["document_id"], d["location"], int(d["variation_id"])))
    conn = db.connect()
    usual.Usual(conn).approve_rule(12, "2027-01-04T08:00:00Z")
    for d in deliveries:
        usual.Usual(conn).deliver(d)
    assert count.ledger(conn) == secondbook.expected([d["body"] for d in deliveries], 12)
