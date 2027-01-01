import itertools
import re

import pytest

from nextquestion import engine
from nextquestion.records import DAYS, NOW, RECORDS
from nextquestion.talks import TALKS

LEADERS = list(TALKS)
PATHS = list(itertools.product("abc", repeat=3))
NUMBER_WORDS = (
    "zero|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|"
    "eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|dozen"
)


def texts(talk):
    """Every visible string of a rendered conversation."""
    if isinstance(talk, dict):
        if "parts" in talk:
            yield "".join(p["text"] for p in talk["parts"])
            return
        for value in talk.values():
            yield from texts(value)
    elif isinstance(talk, list):
        for value in talk:
            yield from texts(value)
    elif isinstance(talk, str):
        yield talk


def stray_numbers(sentence, figures):
    """Numbers in a sentence that no count of the record produced."""
    allowed = {f.shown.lower() for f in figures.values()}
    rest = sentence.lower().replace("two weeks", "")
    found = re.findall(r"\d+|\b(?:" + NUMBER_WORDS + r")\b", rest)
    return [n for n in found if n not in allowed]


def test_a_made_up_figure_is_caught():
    figures = engine.figures("nadia")
    assert stray_numbers("That was 97 changes.", figures) == ["97"]
    assert stray_numbers("She waited eleven days.", figures) == ["eleven"]


def test_the_figures_are_counted_from_the_rows():
    changes = RECORDS["nadia"]["changes"]
    figure = engine.figures("nadia")["by_her"]
    mine = [c["id"] for c in changes if c["approver"] == "Nadia"]
    assert figure.value == len(mine) and figure.rows == mine
    assert len(changes) == 40


@pytest.mark.parametrize("leader", LEADERS)
def test_every_figure_leads_back_to_rows(leader):
    ids = {table: {r["id"] for r in rows} for table, rows in RECORDS[leader].items()}
    for key, figure in engine.figures(leader).items():
        assert set(figure.rows) <= ids[figure.table], key
        if figure.value:
            assert figure.rows, key


@pytest.mark.parametrize("leader", LEADERS)
def test_every_counted_figure_is_said_somewhere(leader):
    said = set()
    for path in PATHS:
        stack = [engine.talk(leader, path)]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                said.add(item.get("figure"))
                stack.extend(item.values())
            elif isinstance(item, list):
                stack.extend(item)
    assert set(engine.figures(leader)) <= said


@pytest.mark.parametrize("leader", LEADERS)
def test_the_record_holds_nothing_approved_after_the_session(leader):
    days = {label: offset for offset, label in DAYS}
    for c in RECORDS[leader]["changes"]:
        if c["wait"] is not None:
            assert days[c["day"]] * 24 + int(c["at"][:2]) + c["wait"] <= NOW, c


@pytest.mark.parametrize("leader", LEADERS)
def test_no_path_says_a_figure_the_record_does_not_give(leader):
    figures = engine.figures(leader)
    for path in PATHS:
        for sentence in texts(engine.talk(leader, path)):
            assert not stray_numbers(sentence, figures), (path, sentence)
            assert "{" not in sentence and "None" not in sentence, (path, sentence)


@pytest.mark.parametrize("leader", LEADERS)
def test_every_path_ends_in_a_note_with_step_day_and_sign(leader):
    for path in PATHS:
        talk = engine.talk(leader, path)
        note = talk["note"]
        for key in ("goal", "behind", "step", "day", "sign", "next_first"):
            assert "".join(p["text"] for p in note[key]["parts"]).strip(), (path, key)
        assert talk["later"]["outcome"] in {"kept", "half", "not"}


@pytest.mark.parametrize("leader", LEADERS)
def test_all_endings_can_be_reached(leader):
    reached = {(engine.seen(leader, p[:2]), p[2]) for p in PATHS}
    assert reached == set(itertools.product((True, False), "abc"))
    outcomes = {engine.talk(leader, p)["later"]["outcome"] for p in PATHS}
    assert outcomes == {"kept", "half", "not"}


@pytest.mark.parametrize("leader", LEADERS)
def test_a_step_not_kept_becomes_smaller_without_reproach(leader):
    for path in PATHS:
        later = engine.talk(leader, path)["later"]
        said = " ".join(texts(later)).lower()
        assert not re.search(r"you should|you didn't|you failed|why didn't|why haven't|i told you", said), path
        if later["outcome"] == "not":
            assert "got in the way" in said and later["smaller"], path


@pytest.mark.parametrize("leader", LEADERS)
def test_the_line_about_a_choice_speaks_of_the_sentence_only(leader):
    for path in PATHS:
        for turn in engine.talk(leader, path)["turns"]:
            effect = "".join(p["text"] for p in turn["effect"]["parts"]).lower()
            assert not re.search(r"\b(you|your|wrong|right|good|bad|best|better|score|points?)\b", effect), effect


def test_advice_is_the_better_choice_once_but_only_after_asking():
    for first_two in itertools.product("abc", repeat=2):
        assert engine.talk("tom", (*first_two, "b"))["later"]["outcome"] == "not"
    assert engine.talk("tom", ("a", "a", "c"))["later"]["outcome"] == "kept"
    assert engine.talk("tom", ("a", "a", "a"))["later"]["outcome"] == "half"


@pytest.mark.parametrize("leader", LEADERS)
def test_an_earlier_turn_does_not_change_when_a_later_choice_does(leader):
    for path in PATHS:
        full = engine.talk(leader, path)["turns"]
        assert engine.talk(leader, path[:1])["turns"] == full[:1]
        assert engine.talk(leader, path[:2])["turns"] == full[:2]


@pytest.mark.parametrize("leader", LEADERS)
def test_no_meeting_ends_on_an_unanswered_question(leader):
    for path in PATHS:
        later = engine.talk(leader, path)["later"]
        if not later["smaller"]:
            assert later["lines"][-1]["who"] == "leader", path
