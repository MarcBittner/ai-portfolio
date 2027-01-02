"""Hand-made traps. Each must be kept from a wrong match by code, or sent to a model under the right kind."""

from whichbuilding.match import settle
from whichbuilding.town import COUNTY, OTHER_COUNTY, Building, Record


def building(**extra):
    base = {"key": "t", "county": COUNTY, "town": "Port Ellery", "predir": "S", "street": "Harbor", "suffix": "Way", "number": "410",
                "parcel": "045-210-07"}
    base.update(extra)
    return Building(**base)


def record(address, **extra):
    base = {"number": "CR-1", "source": "cleanup", "county": COUNTY, "town": "Port Ellery", "address": address,
                "date": "2024-01-01", "truth": "x"}
    base.update(extra)
    return Record(**base)


def test_north_and_south_of_one_street_are_two_buildings():
    got = settle(building(), record("410 N Harbor Way"))
    assert got.verdict == "different" and "North, not South" in got.reason


def test_410_and_410_rear_are_never_joined_by_code():
    b = building(neighbours=("410 Rear S Harbor Way",))
    got = settle(b, record("410 Rear S. Harbor Way"))
    assert got.verdict is None and got.kind == "letter"


def test_suite_200_against_unit_200_in_building_b():
    b = building(letter="A", units=("100", "200"), neighbours=("410 S Harbor Way, Bldg B",))
    got = settle(b, record("410 S Harbor Way, Bldg B, Unit 200"))
    assert got.verdict is None and got.kind == "letter"


def test_hyphen_in_a_house_number_counts_and_in_a_street_name_does_not():
    b = building(predir="", street="Stone-Hill", suffix="Road", number="289-01")
    assert settle(b, record("28901 Stone Hill Rd")).verdict == "different"
    assert settle(b, record("289-01 Stone Hill Rd")).verdict == "same"


def test_a_range_listing_is_not_thrown_out_for_a_number_inside_it():
    got = settle(building(predir="", number="110"), record("100-120 Harbor Way", source="listing"))
    assert got.verdict is None and got.kind == "street"


def test_the_corner_building_under_its_other_street_goes_to_a_model():
    b = building(predir="", other_addresses=(("", "Canal", "Street", "7"),))
    got = settle(b, record("7 Canal St"))
    assert got.verdict is None and got.kind == "buildings"


def test_one_parcel_three_buildings_the_parcel_number_alone_does_not_join():
    b = building(predir="", number="50", neighbours=("52 Harbor Way", "54 Harbor Way"))
    assert settle(b, record("52 Harbor Way", parcel=b.parcel)).verdict == "different"
    got = settle(b, record("50-54 Harbor Way (whole lot)", parcel=b.parcel))
    assert got.verdict is None


def test_a_parcel_split_after_the_case_was_filed():
    b = building(former_parcels=("045-200-01",), history="split")
    got = settle(b, record("Harbor Way, lot 045-200-01", parcel="045-200-01"))
    assert got.verdict is None and got.kind == "lot"


def test_a_renamed_street():
    b = building(predir="", old_street="Depot", renamed="2019-01-01")
    got = settle(b, record("410 Depot Way"))
    assert got.verdict is None and got.kind == "street"


def test_the_same_parcel_number_in_another_county():
    got = settle(building(), record("410 S Harbor Way", county=OTHER_COUNTY, parcel="045-210-07"))
    assert got.verdict == "different" and "county" in got.reason
