import pytest

from lakedesk.lake import Table, readable


@pytest.mark.parametrize("file_type,table_type,ok", [
    ("int", "int", True), ("int", "bigint", True), ("bigint", "int", False), ("float", "double", True),
    ("double", "float", False), ("string", "int", False), ("int", "string", False), ("int", "double", False)])
def test_only_widening_can_be_read(file_type, table_type, ok):
    assert readable(file_type, table_type) is ok


def test_a_renamed_column_reads_as_null_without_an_error(renamed):
    assert renamed.query("Total open")["rows"] == [[None]]
    drift = renamed.drift()
    assert drift["kind"] == "silent"
    assert drift["runs"]["2027-03-02-18"] == {"missing": ["open"], "clash": [], "extra": ["open_a", "open_b"]}
    assert drift["hit"] == ["Total open"]


def test_a_clashing_type_fails_only_the_queries_that_read_it(tiny):
    t = tiny([("site", "string"), ("open", "string")], [("A", "11"), ("B", "5")], [("C", "n/a")])
    assert "HIVE_BAD_DATA" in t.query("Total open")["error"]
    assert t.query("Sites")["rows"] == [[9]]
    assert t.drift()["kind"] == "loud"


def test_a_new_column_is_only_unseen(tiny):
    t = tiny([("site", "string"), ("open", "int"), ("icu", "int")], [("A", 11, 1), ("B", 5, 1)], [("C", 19, 2)])
    assert t.query("Total open")["rows"] == [[35]]
    assert t.drift()["kind"] == "unseen"


def test_sample_lake(lake, tmp_path):
    kinds = {}
    for name in ("hospital_beds", "resource_requests", "shelter_checkins", "road_closures"):
        t = Table.from_sample(tmp_path, lake, name)
        kinds[name] = (t.drift()["kind"], t.hours_old(), t.definition().freshness_hours)
    assert kinds["hospital_beds"][0] == "silent"
    assert kinds["resource_requests"][0] == "loud"
    assert kinds["shelter_checkins"][0] == "unseen"
    assert kinds["road_closures"][0] == "none"
    # 18:40 minus the 12:00 run is 6 h 40 min, over the 6 hours the table allows.
    assert round(kinds["road_closures"][1], 2) == 6.67 and kinds["road_closures"][2] == 6
