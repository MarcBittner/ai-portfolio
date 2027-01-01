"""The six facts against the table worked out by hand in the README."""
import json

import pytest

from factsheet.sheet import make_sheet

HAND = {
    "minutes": ("31.4", "official game record"),
    "threes": ("40.6%", "official game record"),
    "pay": ("$18.2M", "contract file"),
    "height": ("6 ft 4¼ in", "club measurement file"),
    "distance": (None, None),
    "status": ("Available", "medical staff, released to the room"),
}
READERS = ["scout", "coach", "doctor"]


def rows(store, reader):
    return {r["id"]: r for r in make_sheet(store, reader)["rows"]}


@pytest.mark.parametrize("fact", HAND)
def test_fact(store, fact):
    row = rows(store, "scout")[fact]
    assert (row["value"], row["source"]) == HAND[fact]


def test_detail_lines_of_the_hand_table(store):
    scout = rows(store, "scout")
    assert "41 of 101" in scout["threes"]["note"]
    assert "up to $19.6M with the bonus" in scout["pay"]["note"]
    assert scout["distance"]["state"] == "waits"
    assert "last night's camera file" in scout["distance"]["why"]


def test_shared_facts_equal_on_all_three_sheets(store):
    sheets = {r: rows(store, r) for r in READERS}
    for fact in HAND:
        shared = [{k: v for k, v in sheets[r][fact].items() if k != "lines"} for r in READERS]
        assert shared[0] == shared[1] == shared[2], fact


def test_status_lines_per_reader(store):
    health = "Health details stay with the medical staff."
    assert rows(store, "scout")["status"]["lines"] == [health]
    coach = rows(store, "coach")["status"]["lines"]
    assert coach[-1] == health and "at most 24 minutes tonight" in coach[0]
    doctor = " ".join(rows(store, "doctor")["status"]["lines"])
    assert "hamstring" in doctor and "Release a new word if the room should know." in doctor
    assert health not in doctor


def test_same_input_same_bytes(tmp_path):
    from factsheet.sheet import to_bytes
    from factsheet.store import Store

    for reader in READERS:
        a = to_bytes(make_sheet(Store.build(tmp_path / "a.db"), reader))
        assert a == to_bytes(make_sheet(Store.build(tmp_path / "b.db"), reader))


def test_no_file_was_received_before_its_entries():
    from factsheet.store import HERE

    for path in (HERE / "files").glob("*.json"):
        data = json.loads(path.read_text())
        for line in data.get("lines", []):
            assert line.get("entered", line.get("released_at")) <= data["received"], line["id"]
