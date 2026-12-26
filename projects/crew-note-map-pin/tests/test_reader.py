import pytest
from conftest import NET

from notepin.reader import read, status


def facts(text):
    out = {}
    for c in read(NET, text).clauses:
        a = c.anchor and (c.anchor.line or ",".join(c.anchor.ids) or "phone")
        out.setdefault(c.kind, []).append({
            "distance": (c.metres and round(c.metres), c.way, a), "direction": (c.way, a), "road": c.line,
            "bank": c.side, "near": a, "ordinal": (c.n, c.way, a), "marker": ",".join(c.ids), "type": c.word}[c.kind])
    return {k: v[0] if len(v) == 1 else v for k, v in out.items()}


@pytest.mark.parametrize("text, want", [
    ("Culvert washed out on the left bank, about three hundred yards downstream of the Mill Road bridge",
     {"type": "culvert", "bank": "left", "distance": (274, "downstream", "B-1"), "direction": ("downstream", "B-1")}),
    ("300 m north of the Mill Rd bridge", {"distance": (300, None, "B-1"), "direction": ("north", "B-1")}),
    ("From the Mill Road bridge go north half a mile, pipe is plugged",
     {"distance": (805, None, "B-1"), "direction": ("north", "B-1"), "type": "culvert"}),
    ("second culvert north of the Mill Road bridge", {"ordinal": (2, "north", "B-1"), "type": "culvert"}),
    ("culvert on Levee Road just below the Mill Road bridge",
     {"type": "culvert", "road": "Levee Road", "direction": ("downstream", "B-1")}),
    ("C-12 is blocked, right bank", {"marker": "C-12", "bank": "right"}),
    ("C twelve is blocked", {"marker": "C-12"}),
    ("culvert 12 is blocked", {"marker": "C-12"}),
    ("culvert C-99 on South Road", {"type": "culvert", "marker": "", "road": "South Road"}),
    ("the Mill Road bridge has debris on it", {"marker": "B-1"}),
    ("culvert by the Mill Road bridge", {"type": "culvert", "near": "B-1"}),
    ("a quarter mile past Mill Road", {"distance": (402, None, "Mill Road")}),
    ("200 feet east of me", {"distance": (61, None, "phone"), "direction": ("east", "phone")}),
    ("1,200 feet up from pump station three", {"distance": (366, None, "P-3")}),
    ("above the Mill Road bridge, about 600 yards", {"distance": (549, "upstream", "B-1"), "direction": ("upstream", "B-1")}),
    ("culvert is gone", {"type": "culvert"}),
    ("culvert on the north side of the river", {"type": "culvert", "bank": "north"}),
    ("two hundred and fifty metres downriver from the bridge",
     {"distance": (250, "downstream", "B-1"), "direction": ("downstream", "B-1")}),
])
def test_what_a_note_states(text, want):
    assert facts(text) == want


@pytest.mark.parametrize("text, want", [
    ("300 yards north, sorry, south of the Mill Road bridge", {"distance": (274, None, "B-1"), "direction": ("south", "B-1")}),
    ("C-2, correction, C-12", {"marker": "C-12"}),
    ("culvert on Levee Road. Scratch that, it is on South Road", {"type": "culvert", "road": "South Road"}),
    ("400 yards upstream of the Mill Road bridge, sorry, downstream",
     {"distance": (366, "downstream", "B-1"), "direction": ("downstream", "B-1")}),
    ("culvert on South Road, not on Levee Road", {"type": "culvert", "road": "South Road"}),
])
def test_corrections_and_denials(text, want):
    assert facts(text) == want


def test_a_road_in_a_bridge_name_is_not_a_road_the_asset_is_on():
    assert "road" not in facts("culvert 300 yards north of the Mill Road bridge")


def test_quotes_are_the_exact_words():
    text = "Culvert out, LEFT bank, 300 yds below the Mill Road bridge."
    for c in read(NET, text).clauses:
        assert c.quote and c.quote in text


@pytest.mark.parametrize("text, want", [
    ("washed out", "washed out"), ("not washed out, just some debris", "blocked"), ("water's over the road", "water over the road"),
    ("not blocked, running fine", "working"), ("pump has no power", "no power"), ("not running", "no power"), ("hello", "not stated")])
def test_status(text, want):
    assert status(text) == want


@pytest.mark.parametrize("text", ["", "   ", "???", "a " * 300, "north " * 100, "sorry sorry sorry", "\x00\ud83d culvert İ",
                                  "one hundred " * 50, "second culvert", "300 yards north of"])
def test_odd_input_reads_without_an_error(text):
    read(NET, text)
