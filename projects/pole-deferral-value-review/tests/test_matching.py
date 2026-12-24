import pytest

from polereview.matching import Settings, key, match

FT = 0.3048
LAT = 1 / 111_320


def p(pole_id, metres_north, circuit="C1"):
    return {"pole_id": pole_id, "lat": 30 + metres_north * LAT, "lon": -140.0, "circuit": circuit}


def o(order_id, ref="", metres_north=None, circuit="C1"):
    lat = None if metres_north is None else 30 + metres_north * LAT
    return {"order_id": order_id, "pole_ref": ref, "lat": lat, "lon": None if lat is None else -140.0,
            "circuit": circuit}


def run(poles, orders, hand=None):
    return {r.order_id: r for r in match(poles, orders, Settings(), hand or {})}


@pytest.mark.parametrize("ref", ["P-00412", "0412", " 412 ", "p 412", "Pole 412", "P-00 412"])
def test_ids_are_cleaned(ref):
    assert key(ref) == key("0412")


def test_suffix_needs_a_position():
    r = run([p("0412", 0)], [o("a", "412A", 3)])
    assert (r["a"].pole_id, r["a"].how) == ("0412", "id")
    r = run([p("0412", 0)], [o("a", "412A")])
    assert r["a"].pole_id is None and "412A" in r["a"].reason


def test_swapped_numbers_are_ambiguous():
    r = run([p("0733", 0), p("0734", 60)], [o("a", "0733", 61), o("b", "0734", 1)])
    assert [r[i].how for i in "ab"] == ["ambiguous", "ambiguous"]
    assert "0734" in r["a"].reason and r["a"].pole_id is None


def test_two_poles_six_metres_apart_are_ambiguous():
    r = run([p("1", 0), p("2", 6)], [o("a", "", 2), o("b", "", 4)])
    assert [r[i].how for i in "ab"] == ["ambiguous", "ambiguous"]


def test_best_pair_wins_whatever_the_file_order():
    orders = [o("far", "", 14), o("near", "", 1)]
    for rows in (orders, orders[::-1]):
        r = run([p("1", 0)], rows)
        assert r["near"].pole_id == "1" and r["far"].pole_id is None and "closer" in r["far"].reason


def test_circuit_and_distance_are_respected():
    r = run([p("1", 0, "C2")], [o("a", "", 1), o("b", "", 40, "C2"), o("c")])
    assert all(x.pole_id is None for x in r.values())
    assert "no pole number and no position" in r["c"].reason


def test_two_orders_for_one_number_are_listed():
    r = run([p("1", 0)], [o("a", "1"), o("b", "P-1")])
    assert [r[i].how for i in "ab"] == ["ambiguous", "ambiguous"]


def test_a_match_by_hand_comes_first():
    r = run([p("0733", 0), p("0734", 60)], [o("a", "0733", 61), o("b", "0734", 1)], {"a": "0734"})
    assert (r["a"].pole_id, r["a"].how) == ("0734", "hand")
    assert r["b"].how == "ambiguous"


def test_an_order_on_a_taken_pole_does_not_slide_to_the_neighbour():
    r = run([p("1", 0), p("2", 12)], [o("a", "1", 0), o("b", "", 0)])
    assert r["a"].pole_id == "1" and r["b"].pole_id is None and "already has an order" in r["b"].reason
