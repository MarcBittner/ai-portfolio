import pytest
from deltalake import DeltaTable

from changeload import data, lake


def live(rows):
    return [r for r in rows if not r["deleted"]]


def merge_by_arrival(path, changes):
    """The first, simple merge: the last change to arrive wins."""
    latest = {c["order_id"]: c for c in changes}
    (
        DeltaTable(path)
        .merge(
            lake._table(list(latest.values())),
            predicate="t.order_id = s.order_id",
            source_alias="s",
            target_alias="t",
        )
        .when_matched_update_all()
        .when_not_matched_insert_all()
        .execute()
    )


def both_ways(tmp_path, changes):
    before = data.before_rows()
    path = str(tmp_path / "new")
    lake.full_load(path, before)
    lake.merge_changes(path, changes)
    return data.apply_at_source(before, changes), lake.read_rows(path)


@pytest.mark.parametrize("name", list(data.NIGHTS))
def test_the_changes_only_load_holds_what_the_full_load_holds(tmp_path, name):
    old, new = both_ways(tmp_path, data.night(name).changes)
    assert live(new) == old


def test_merging_by_arrival_time_gets_the_late_night_wrong(tmp_path):
    """The first, simple merge: kept as the case that shows why the change number decides."""
    night = data.night("late")
    before = data.before_rows()
    path = str(tmp_path / "simple")
    lake.full_load(path, before)
    merge_by_arrival(path, night.changes)
    truth = {r["order_id"]: r for r in data.apply_at_source(before, night.changes)}
    wrong = [r for r in live(lake.read_rows(path)) if r != truth[r["order_id"]]]
    assert [r["order_id"] for r in wrong] == [night.focus]


def test_a_repeat_changes_nothing_and_the_same_night_twice_gives_the_same_table(tmp_path):
    changes = data.night("twice").changes
    path = str(tmp_path / "new")
    lake.full_load(path, data.before_rows())
    lake.merge_changes(path, changes)
    first = lake.read_rows(path)
    again = lake.merge_changes(path, changes)
    assert lake.read_rows(path) == first
    assert again["num_target_rows_updated"] == again["num_target_rows_inserted"] == 0


def test_a_change_that_arrives_a_night_late_does_not_overwrite_or_revive(tmp_path):
    for name in ("late", "deleted"):
        changes = data.night(name).changes
        focus = [c for c in changes if c["order_id"] == data.night(name).focus]
        stale = min(focus, key=lambda c: c["change_seq"])
        path = str(tmp_path / name)
        lake.full_load(path, data.before_rows())
        lake.merge_changes(path, [c for c in changes if c != stale])
        first = lake.read_rows(path)
        lake.merge_changes(path, [stale])
        assert lake.read_rows(path) == first


def test_a_deleted_order_leaves_the_live_rows(tmp_path):
    night = data.night("deleted")
    old, new = both_ways(tmp_path, night.changes)
    assert night.focus not in {r["order_id"] for r in live(new)}
    assert night.focus not in {r["order_id"] for r in old}
