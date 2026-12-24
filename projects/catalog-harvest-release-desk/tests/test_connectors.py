import pytest

from harvestdesk import connectors as c
from harvestdesk import samples

ROWS = [{"identifier": f"r{n}", "title": f"Row {n}"} for n in range(96)]


def test_the_api_read_survives_a_rate_limit_and_collects_every_page():
    read = c.read_api(c.paged_api(ROWS))
    assert (read.rows, read.declared, read.problem) == (ROWS, 96, "")
    assert any("429" in line for line in read.log)


def test_an_empty_page_is_not_the_end_and_the_next_read_goes_on_from_there():
    cut = c.read_api(c.paged_api(ROWS, "empty_page"))
    assert (len(cut.rows), cut.resume["page"]) == (60, 4)
    assert "page 4 answered 200 with an empty list" in cut.problem
    rest = c.read_api(c.paged_api(ROWS), cut.resume)
    assert rest.rows == ROWS and not any(line.startswith("Page 1") for line in rest.log)


def test_pages_of_two_versions_are_never_mixed():
    read = c.read_api(c.paged_api(ROWS, "changes"))
    assert read.rows == ROWS and any("Started again" in line for line in read.log)
    cut = c.read_api(c.paged_api(ROWS, "empty_page"))
    newer = [r | {"title": "New"} for r in ROWS]
    assert c.read_api(c.paged_api(newer), cut.resume).rows == newer


def test_a_drop_with_a_bad_checksum_is_left_out(tmp_path):
    c.write_drop(tmp_path / "d", ROWS)
    assert c.read_drop(tmp_path / "d").rows == ROWS
    cut = c.read_drop(tmp_path / "d", "cut_off")
    assert (len(cut.rows), cut.declared) == (76, 96) and "part-0002.jsonl" in cut.problem
    (tmp_path / "d/part-0001.jsonl").unlink()
    assert len(c.read_drop(tmp_path / "d").rows) == 76


def test_the_database_read_rebuilds_the_records_and_reports_withdrawals(tmp_path):
    rows, gone = samples.build()["challenges"][1], samples.WITHDRAWN["challenges"]
    c.write_database(tmp_path / "s.db", rows, gone)
    read = c.read_database(tmp_path / "s.db")
    assert read.rows == [r for r in rows if r["identifier"] not in gone]
    assert (read.declared, read.withdrawn) == (41, gone)
    cut = c.read_database(tmp_path / "s.db", "dropped")
    assert len(cut.rows) + len(cut.withdrawn) == 20 and "connection dropped after 20 of 41" in cut.problem


@pytest.mark.parametrize("source, count", [("earth", 96), ("planetary", 48), ("challenges", 40)])
def test_last_nights_catalog_is_valid(source, count):
    from harvestdesk.rules import validate
    live = samples.build()[source][0]
    assert len({r["identifier"] for r in live}) == count and not any(map(validate, live))
