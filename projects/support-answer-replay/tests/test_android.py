from pathlib import Path

import pytest

from answer_replay.android import SCOPE, BadDump, check_screen, read_screen
from answer_replay.answers import parse
from answer_replay.library import DATA

DUMPS = Path(__file__).parent / "dumps"
SCREEN = DATA / "screen.xml"


def answer(*controls):
    steps = "\n".join(f"{n}. Tap **{c}**." for n, c in enumerate(controls, 1))
    return parse(f"---\nid: x\ntitle: x\ngoal: screen y\n---\n{steps}")


def check(name, *controls):
    r = check_screen((SCREEN if name == "screen.xml" else DUMPS / name).read_text(), answer(*controls))
    return r, [s.status for s in r.steps]


def test_a_whole_dump_with_the_line_that_adb_adds():
    r, status = check("screen.xml", "Pause", "SIM & eSIM", "My line", "Pause now")
    assert status == ["on this screen", "on this screen", "text only", "not on this screen"]
    assert r.package == "com.example.northbeam" and r.scope == SCOPE
    assert r.could_not_read == ["1 tappable element has no words, such as an icon without a description."]


def test_switches_disabled_rows_and_web_content():
    r, status = check("network.xml", "Calling over Wi-Fi", "Roaming", "Wi-Fi calling", "navigate up")
    assert status == ["on this screen", "switched off", "not on this screen", "on this screen"]
    assert r.could_not_read == ["Part of this screen is a web page. Its controls may be missing from the dump."]


def test_a_dump_cut_in_half_says_what_is_missing():
    r, status = check("my_line_cut.xml", "Pause", "SIM & eSIM")
    assert status == ["on this screen", "not on this screen"]
    assert len(r.could_not_read) == 1 and "Everything after it is missing" in r.could_not_read[0]


@pytest.mark.parametrize("text", ["hello", "<hierarchy rotation='0'></hierarchy>",
                                  "<!DOCTYPE x [<!ENTITY a 'b'>]><hierarchy><node text='&a;'/></hierarchy>"])
def test_other_files_are_refused(text):
    with pytest.raises(BadDump):
        read_screen(text)
