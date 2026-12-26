import base64

import numpy as np
import pytest
from conftest import NET, PLANE

from notepin.geo import OnLine, cone
from notepin.shapes import Anchor, Answer, Clause, Fix, Reading, Settings
from notepin.solver import areas, decide, phone_radius

S = Settings()
BRIDGE = Anchor(name="Mill Road bridge", ids=["B-1"])
CULVERT = Clause(kind="type", word="culvert", quote="culvert")
LEFT = Clause(kind="bank", side="left", line="Long River", quote="left bank")
DOWN = Clause(kind="direction", way="downstream", anchor=BRIDGE, quote="downstream of the Mill Road bridge")


def far(metres, way="downstream"):
    return Clause(kind="distance", metres=metres, way=way, anchor=BRIDGE, quote=f"{metres} metres")


def note(*clauses):
    return Reading(clauses=list(clauses))


def fix(x, y, accuracy=12, age=20):
    lon, lat = PLANE.to_lonlat([x, y])[0]
    return Fix(lon=lon, lat=lat, accuracy=accuracy, age=age)


def test_one_degree_matches_the_published_lengths_at_45_degrees():
    assert PLANE.north == pytest.approx(111_132, abs=2)
    assert PLANE.east == pytest.approx(78_847, abs=2)


def test_sides_and_distance_along_a_line():
    on = OnLine(np.array([[50.0, 10.0], [50.0, -10.0], [110.0, 40.0]]), np.array([[0.0, 0], [100, 0], [100, 100]]))
    assert on.left.tolist() == [10, -10, -10]
    assert on.along.tolist() == [50, 50, 140]


def test_side_is_right_at_a_sharp_corner():
    # East, then back north-west. (110, -5) is outside the corner, so on the right for both segments' travel.
    on = OnLine(np.array([[110.0, -5.0], [110.0, 5.0]]), np.array([[0.0, 0], [100, 0], [0, 100]]))
    assert (on.left < 0).all()


def test_many_points_give_the_same_answer_in_pieces(monkeypatch):
    points, line = np.random.default_rng(1).uniform(-50, 150, (500, 2)), np.array([[0.0, 0], [100, 0], [100, 100]])
    whole = OnLine(points, line)
    monkeypatch.setattr("notepin.geo.PIECE", 14)
    pieces = OnLine(points, line)
    assert np.array_equal(whole.left, pieces.left) and np.array_equal(whole.along, pieces.along)


def test_cone_is_in_metres():
    # 100 m due east is 30 degrees outside a cone of 60 around north: 100 * sin(30) = 50.
    assert cone(np.array([[100.0, 0.0]]), 0, 60)[0] == pytest.approx(-50)
    assert cone(np.array([[0.0, -100.0]]), 0, 60)[0] == pytest.approx(-100)


def test_facts_that_agree_place_the_pin():
    # C-2 is 300 m downstream on the left. C-11 is 150 m on the wrong side. C-3 is 300 - 75 = 225 m too far.
    got = decide(NET, note(CULVERT, LEFT, far(300), DOWN), None, S)
    assert (got["state"], got["asset"]) == ("placed", "C-2")
    rivals = {r["id"]: r["worst"] for r in got["rivals"]}
    assert rivals["C-11"] == -150 and rivals["C-3"] == -225


def test_two_banks_fit_so_it_asks_and_the_answer_settles_it():
    reading = note(CULVERT, far(300), DOWN)
    got = decide(NET, reading, None, S)
    assert got["state"] == "ask" and set(got["could"]) == {"C-2", "C-11"}
    assert got["question"]["key"] == "road"
    got = decide(NET, reading, None, S, [Answer(key="road", value="South Road")])
    assert (got["state"], got["asset"]) == ("placed", "C-11")
    got = decide(NET, reading, None, S, [Answer(key="road", value=None)])
    assert got["state"] == "ask" and got["question"]["key"] == "bank"


def test_crew_that_cannot_answer_leaves_the_note_unplaced():
    cannot = [Answer(key=k, value=None) for k in ("road", "bank", "which")]
    got = decide(NET, note(CULVERT, far(300), DOWN), None, S, cannot)
    assert got["state"] == "none" and got["asset"] is None


def test_phone_on_the_other_bank_is_a_conflict_and_not_the_nearest_pin():
    # The phone is 10 m from C-11. Its circle is 1.62 * 12 + 75 = 94 m, and C-2 is 310 m away.
    here = fix(300, -160)
    reading = note(CULVERT, LEFT, far(300), DOWN)
    got = decide(NET, reading, here, S)
    assert phone_radius(here, S) == pytest.approx(94.5, abs=0.2)
    assert got["state"] == "conflict" and got["asset"] is None
    assert got["nearest"] == {"id": "C-11", "metres": 10}
    assert [(r["clauses"], r["assets"]) for r in got["relax"]] == [([0], ["C-2"]), ([2], ["C-11"])]
    assert "310 m away, across the river" in got["relax"][0]["ask"]
    assert decide(NET, reading, here, S, dropped=[0])["asset"] == "C-2"
    assert decide(NET, reading, here, S, dropped=[2])["asset"] == "C-11"


def test_a_runner_up_that_only_just_misses_stops_the_pin():
    # 480 m allows 360 to 600. C-3 fits at 600. C-4 at 645 misses by 45, C-2 at 300 by 60.
    reading = note(CULVERT, LEFT, far(480), DOWN)
    assert decide(NET, reading, None, S)["asset"] == "C-3"
    got = decide(NET, reading, None, Settings(gap=50))
    assert got["state"] == "ask" and set(got["could"]) == {"C-3", "C-4"}
    assert got["question"]["key"] == "which"


def test_nothing_fits_exactly_but_two_come_close():
    # 450 m allows 337.5 to 562.5. C-2 and C-3 each miss by 37.5.
    reading = note(CULVERT, LEFT, far(450), DOWN)
    got = decide(NET, reading, None, S)
    assert got["state"] == "ask" and set(got["could"]) == {"C-2", "C-3"}
    assert decide(NET, reading, None, S, [Answer(key="which", value="C-3")])["asset"] == "C-3"


def test_an_old_phone_position_counts_for_less_and_then_for_nothing():
    # 60 s are free, then 8 m a second: 120 s adds 480 m. 300 s adds 1,920 m, more than is worth using.
    assert phone_radius(fix(0, 0, age=120), S) == pytest.approx(574.5, abs=0.2)
    got = decide(NET, note(CULVERT, LEFT, far(300), DOWN), fix(-1800, -900, age=300), S)
    assert got["clauses"][0]["useless"] and got["asset"] == "C-2"


def test_one_fact_alone_needs_a_second():
    got = decide(NET, note(Clause(kind="marker", ids=["C-2"], quote="C-2")), None, S)
    assert got["state"] == "ask" and got["question"]["key"] == "confirm"
    assert decide(NET, note(CULVERT), None, S)["state"] == "none"
    assert decide(NET, note(), None, S)["state"] == "none"


def test_a_misheard_number_is_caught_by_the_other_facts():
    wrong = Clause(kind="marker", ids=["C-12"], quote="C-12")
    got = decide(NET, note(wrong, LEFT, far(300), DOWN), None, S)
    assert got["state"] == "conflict"
    assert got["relax"][0]["assets"] == ["C-2"] and got["relax"][0]["clauses"] == [0]


def test_a_number_that_is_not_on_the_map_is_a_conflict_not_a_guess():
    unknown = Clause(kind="marker", ids=[], quote="C-99")
    assert decide(NET, note(unknown, CULVERT, LEFT, far(300), DOWN), None, S)["state"] == "conflict"


def test_counting_along_a_road():
    second = Clause(kind="ordinal", n=2, way="north", word="culvert", anchor=BRIDGE, quote="second culvert north")
    mill = Clause(kind="road", line="Mill Road", quote="on Mill Road")
    assert decide(NET, note(CULVERT, second, mill), None, S)["asset"] == "C-22"


def test_from_here_is_not_used_when_the_phone_is_set_aside():
    here = Clause(kind="distance", metres=300, anchor=Anchor(name="the phone", phone=True), quote="300 m from me")
    got = decide(NET, note(CULVERT, here, LEFT), None, S)
    assert got["clauses"][1]["useless"]


def test_the_shaded_area_agrees_with_the_decision():
    reading = note(CULVERT, LEFT, far(300), DOWN)
    a = areas(NET, reading, fix(300, -160), S)
    assert a["masks"][1] is None
    bits = np.unpackbits(np.frombuffer(base64.b64decode(a["masks"][2]), np.uint8))[: a["cols"] * a["rows"]]
    grid = bits.reshape(a["rows"], a["cols"])
    # North of the river is the left bank, and the first row is the north edge.
    assert grid[0].all() and not grid[-1].any()


def test_a_distance_from_the_phone_replaces_its_circle_and_carries_its_blur():
    # The phone is at (500, 150). 200 m west is (300, 150) = C-2. Allowed: 50 + 1.62 * 10 = 66 m.
    me = Anchor(name="the phone", phone=True)
    here = [Clause(kind="distance", metres=200, anchor=me, quote="200 m west of me"),
            Clause(kind="direction", way="west", anchor=me, quote="200 m west of me")]
    got = decide(NET, note(CULVERT, *here), fix(500, 150, 10), S)
    assert got["asset"] == "C-2" and got["clauses"][0]["useless"]


def test_words_may_overrule_the_phone_only_when_the_setting_says_so():
    reading, here = note(CULVERT, LEFT, far(300), DOWN), fix(300, -160)
    got = decide(NET, reading, here, Settings(words_first=True))
    assert (got["state"], got["asset"]) == ("placed", "C-2") and "overrule" in got["reason"]
    assert decide(NET, note(CULVERT, far(300), DOWN), here, Settings(words_first=True))["asset"] == "C-11"


def test_two_slips_are_named_together_when_one_is_not_enough():
    # Said: right bank and marker C-1. Meant: C-2. Without either one, the 300 m downstream on Levee Road is C-2.
    levee = Clause(kind="road", line="Levee Road", quote="Levee Road")
    right = Clause(kind="bank", side="right", line="Long River", quote="right bank")
    got = decide(NET, note(Clause(kind="marker", ids=["C-1"], quote="C-1"), right, levee, far(300), DOWN), None, S)
    assert [(r["clauses"], r["assets"]) for r in got["relax"]] == [([0, 1], ["C-2"])]
    assert decide(NET, note(right, levee, far(300), DOWN), None, S)["relax"][0]["clauses"] == [0]
