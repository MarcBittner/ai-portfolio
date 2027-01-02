"""Twenty-four loads whose answers were worked out with pencil sums before the search was written.

Empty truck: 10,000 front, 17,500 middle, 15,500 rear, 43,000 in all. So the cars may add
2,000 front, 16,500 middle, 18,500 rear and 37,000 in all. Shares per place are in truck.json.
"""

import json

import pytest

from haulplan import search

TRUCK = search.load_truck()
KINDS = json.loads((search.DATA / "kinds.json").read_text())


def cars(*groups):
    """Each group is (count, kind or (length, height, weight), stop)."""
    out = []
    for count, kind, stop in groups:
        k = KINDS[kind] if isinstance(kind, str) else dict(zip(("length", "height", "weight"), kind))
        for _ in range(count):
            out.append({"id": f"c{len(out)}", "stop": stop, **k})
    return out


def empty_rear(pounds):
    return {**TRUCK, "empty": {**TRUCK["empty"], "rear": pounds}}


FITS = None
CASES = {
    # 9 x 3,700: front 11,850, middle 32,115, rear 32,335, total 76,300.
    "nine family cars": (cars((9, "family car", 0)), TRUCK, FITS),
    # 9 x 5,600 = 50,400, total 93,400.
    "nine electric SUVs": (cars((9, "electric SUV", 0)), TRUCK, ("gross", 13400)),
    # 9 x 2,900: front 11,450, middle 28,955, rear 28,695.
    "nine small cars": (cars((9, "small car", 0)), TRUCK, FITS),
    # Only place 9 is higher than 80 inches; the second van is 20 inches over the next best places.
    "two tall vans": (cars((2, "tall van", 0)), TRUCK, ("tall", 20)),
    # The van leaves first from the rear, so it is in nobody's way.
    "tall van first, one behind": (cars((1, "tall van", 0), (1, "family car", 1)), TRUCK, FITS),
    # Van in 9 leaves last: five earlier cars just fit on the top deck (places 1-5). Rear 33,935.
    "tall van last, five earlier cars": (
        cars((1, "tall van", 1), (5, "family car", 0), (3, "family car", 1)), TRUCK, FITS),
    # Six earlier cars, five top places: one must be stuck behind the van.
    "tall van last, six earlier cars": (
        cars((1, "tall van", 1), (6, "family car", 0), (2, "family car", 1)), TRUCK, ("order", None)),
    # 6 x 5,600 + 3 x 3,700 = 44,700, total 87,700.
    "six electric SUVs and three cars": (
        cars((6, "electric SUV", 0), (3, "family car", 0)), TRUCK, ("gross", 7700)),
    # Rear 28,700 + 5,300 = 34,000.
    "rear exactly at the limit": (cars((1, "tall van", 0)), empty_rear(28700), FITS),
    "rear one pound over": (cars((1, "tall van", 0)), empty_rear(28701), ("rear", 1)),
    # Four of them only fit places 3, 5, 8, 9: rear 15,500 + 6,900 x 3.05 = 36,545. Total only 70,600.
    "light in all, too heavy behind": (cars((4, "electric pickup", 0)), TRUCK, ("rear", 2545)),
    # 245 inches, places end at 240.
    "too long": (cars((1, (245, 60, 4000), 0)), TRUCK, ("long", 5)),
    "too heavy for any place": (cars((1, (180, 60, 7600), 0)), TRUCK, ("place_weight", 100)),
    # Places 3, 5, 8, 9 take a pickup; the fifth is too long and too high for the others.
    "five pickups": (cars((5, "pickup", 0)), TRUCK, ("tall+long", None)),
    # All one dealer, so any of them may leave first. Rear 31,460.
    "one dealer, three pickups and a tall van": (
        cars((3, "pickup", 0), (1, "tall van", 0)), TRUCK, FITS),
    # Place 8 is behind the van in 9, so only 3 and 5 are left for three earlier pickups.
    "three earlier pickups behind a tall van": (
        cars((3, "pickup", 0), (1, "tall van", 1)), TRUCK, ("order", None)),
    "tall van first, three pickups later": (cars((1, "tall van", 0), (3, "pickup", 1)), TRUCK, FITS),
    # Big places 3, 5, 8, 9. Rear with the heavy one in 3 is 33,600; in 8 it is 34,080.
    "heavy one only in the middle": (
        cars((1, "electric pickup", 0), (3, (231, 78, 5300), 0), (3, "family car", 0)), TRUCK, FITS),
    # 600 miles at 50 mph is 12 hours.
    "too far": (cars((1, "family car", 0)), TRUCK, ("far", 60)),
    # 550 miles is exactly 11 hours.
    "as far as allowed": (cars((1, "family car", 0)), TRUCK, FITS),
    # 9 x 4,050: front 12,025, middle 33,498, rear 33,928, total 79,450.
    "front axle over": (cars((9, (192, 57, 4050), 0)), TRUCK, ("front", 25)),
    "three dealers, three cars each": (
        cars((3, "family car", 0), (3, "family car", 1), (3, "family car", 2)), TRUCK, FITS),
    "one inch too high": (cars((1, (200, 103, 5000), 0)), TRUCK, ("tall", 1)),
    "ten cars, nine places": (cars((10, "small car", 0)), TRUCK, ("places", 1)),
}
MILES = {"too far": 600, "as far as allowed": 550}


def test_there_are_twenty_four():
    assert len(CASES) == 24


@pytest.mark.parametrize("name", CASES)
def test_hand_load(name):
    load, truck, expected = CASES[name]
    verdict = search.judge(load, truck, miles=MILES.get(name, 100))
    if expected is FITS:
        assert verdict["fits"], verdict
        assert sorted(verdict["places"]) == sorted(c["id"] for c in load)
    else:
        assert not verdict["fits"]
        assert (verdict["rule"], verdict["excess"]) == expected


def test_heaviest_car_ends_up_in_the_middle():
    load, truck, _ = CASES["heavy one only in the middle"]
    assert search.judge(load, truck, miles=100)["places"]["c0"] == 3
