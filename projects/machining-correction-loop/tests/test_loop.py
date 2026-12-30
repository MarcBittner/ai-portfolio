from fastapi.testclient import TestClient

from cncloop import gcode, loop
from cncloop.api import app

client = TestClient(app)


def shapes(text):
    return [(f["kind"], f["x_mm"], f["y_mm"], f["diameter_mm"], f["depth_mm"]) for f in gcode.read(text)["features"]]


def test_two_programming_styles_give_the_same_intent():
    assert shapes(gcode.ABSOLUTE) == shapes(gcode.INCREMENTAL)
    assert shapes(gcode.ABSOLUTE)[0] == ("Milled bore", 40.0, 30.0, 32.0, 8.0)
    assert len(shapes(gcode.ABSOLUTE)) == 5


def test_unknown_code_is_refused_with_its_line():
    answer = client.post("/api/read", json={"text": "G21\nG68 X0 Y0 R30"})
    assert answer.status_code == 422 and "Line 2: G68" in answer.json()["detail"]


def test_approving_corrections_brings_a_wearing_tool_back():
    left = loop.cycle("wear", [{"action": "keep"}] * 14)["readings"][0]
    fixed = loop.cycle("wear", [{"action": "approve", "note": "checked"}] * 14)["readings"][0]
    assert not left["in_tolerance"]
    assert fixed["in_tolerance"]


def test_a_dirty_probe_is_held_and_needs_a_reason():
    before = [{"action": "approve"}] * 5
    seen = loop.cycle("chip", before)
    assert seen["part"] == 6 and seen["held"] and seen["suggested"] == "discard"
    answer = client.post("/api/cycle", json={"scenario": "chip", "history": before + [{"action": "approve"}]})
    assert answer.status_code == 422 and "needs a reason" in answer.json()["detail"]
    kept = loop.cycle("chip", before + [{"action": "discard"}])
    assert kept["log"][-1]["correction_after_mm"] == kept["log"][-2]["correction_after_mm"]


def test_learned_correction_beats_none_and_last_error():
    for row in loop.compare(40)["rows"]:
        got = {m: r["average_error_percent_of_tolerance"] for m, r in row["results"].items()}
        assert got["learned"] < got["last"] and got["learned"] < got["none"], (row["scenario"], got)
