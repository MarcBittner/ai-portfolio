"""Absence counts only when the copy covers the time."""

from datetime import datetime

from callprep import db, status, sync

LATE = {"row_id": "oh-x", "kind": "contacts", "happened_at": "2027-01-03T19:40:00-06:00", "text": "Contact added"}


def covered(cur):
    return cur.execute(db.sql("read_cover")).fetchone()["covered_until"]


def rows(cur):
    return cur.execute(db.sql("read_rows")).fetchall()


def batch(complete):
    return {"batch_id": "b", "complete": complete, "covered_until": "2027-01-04T06:00:00-06:00", "rows": [LATE]}


def open_house(cur):
    record = {
        "kind": "contacts", "subject": "open house", "first_said": "2026-12-18", "due": "2027-01-03", "count": None,
        "moved": False, "kept": False, "dropped": False,
    }
    return status.place(record, rows(cur), covered(cur), "America/Chicago", datetime.fromisoformat(
        "2027-01-04T09:40:00-06:00"))["state"]


def test_half_a_batch_does_not_move_the_point_but_its_rows_can_prove_kept():
    with db.for_client("dana") as cur:
        before = covered(cur)
        assert open_house(cur) == "syncing"
        sync.load_batch(cur, "dana", batch(complete=False))
        assert covered(cur) == before
        assert open_house(cur) == "kept"


def test_the_point_never_says_no_record_for_a_day_it_does_not_cover():
    with db.for_client("dana") as cur:
        sync.load_batch(cur, "dana", {**batch(complete=False), "rows": []})
        assert open_house(cur) == "syncing"
        sync.load_batch(cur, "dana", {**batch(complete=True), "rows": []})
        assert open_house(cur) == "no_record"


def test_the_same_batch_twice_changes_nothing():
    with db.for_client("dana") as cur:
        sync.load_batch(cur, "dana", batch(complete=True))
        once = (rows(cur), covered(cur))
        sync.load_batch(cur, "dana", batch(complete=True))
        assert (rows(cur), covered(cur)) == once


def test_one_visitors_batch_is_gone_for_the_next():
    with db.for_client("dana") as cur:
        sync.load_batch(cur, "dana", batch(complete=True))
    with db.for_client("dana") as cur:
        assert not any(r["row_id"] == "oh-x" for r in rows(cur))
