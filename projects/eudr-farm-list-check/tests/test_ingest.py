import pytest

from farmcheck import ingest


def raw(**kw):
    return {**dict.fromkeys(ingest.COLUMNS, ""), "farmer_ref": "A", "country": "CO", **kw}


def test_swapped_columns_are_put_back_and_noted():
    out = ingest.parse_row(raw(latitude="-75.700000", longitude="4.800000"))
    assert out["wkt"] == "POINT(-75.7 4.8)"
    assert "latitude and longitude were swapped, put back" in out["transforms"]


def test_comma_decimals_and_open_ring():
    out = ingest.parse_row(raw(polygon="4,800000 -75,700000; 4,801000 -75,700000; 4,801000 -75,701000"))
    assert out["wkt"].count(",") == 3
    assert out["transforms"] == ["comma decimals read as points", "open polygon ring closed"]


@pytest.mark.parametrize("cell", ["abc", "1e999", "nan", "95.0"])
def test_bad_coordinates_become_a_row_error(cell):
    out = ingest.parse_row(raw(latitude=cell, longitude="-75.700000"))
    assert out["error"] and out["wkt"] is None


def test_missing_column_is_refused():
    with pytest.raises(ingest.BadList):
        ingest.read_csv("farmer_ref,country\nA,CO")
