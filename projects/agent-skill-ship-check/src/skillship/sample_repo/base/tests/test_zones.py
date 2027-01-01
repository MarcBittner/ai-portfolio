import pytest

from parcel import zones


def test_zone_by_prefix():
    assert zones.zone_of("10115") == 1


def test_unknown_postcode_is_refused():
    with pytest.raises(ValueError):
        zones.zone_of("55555")
