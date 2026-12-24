"""Model output is used only when code can show that it names the same controls in the same order."""
import json

import pytest

from answer_replay.cli import main
from answer_replay.evaluate import evaluate
from answer_replay.library import sample_map
from answer_replay.llm import PICK, pick, wording_problem
from answer_replay.service import Service

GOOD = ["First open **Account**.", "Then go to **Security**.", "Tap **Suspend service** to stop the line."]


@pytest.mark.parametrize("lines,why", [
    (GOOD, ""),
    ([*GOOD, "Tap **Help**."], "number of steps"),
    ([GOOD[0], GOOD[1], "Tap **Suspend service**, then **Help**."], "dropped, added or reordered"),
    ([GOOD[1], GOOD[0], GOOD[2]], "dropped, added or reordered"),
    ([GOOD[0], "Go on.", GOOD[2]], "dropped, added or reordered"),
    ([GOOD[0], "Go to **Security**, not Live chat or Calls and voicemail.", GOOD[2]], "another control"),
    ("Tap things", "not a list"),
])
def test_wording_is_checked(lines, why):
    problem = wording_problem(lines, ["Account", "Security", "Suspend service"], sample_map("8.4.0"))
    assert why in problem and bool(problem) == bool(why)


@pytest.mark.parametrize("reply,wording", [
    (json.dumps(GOOD), "written by a model, checked"),
    (json.dumps([GOOD[0], GOOD[1], "Tap **Suspend service**, then **Help**."]), "written by a template"),
    ("Sorry, I cannot do that.", "written by a template"),
])
def test_a_repair_with_bad_model_wording_uses_the_template(tmp_path, reply, wording):
    service = Service(tmp_path, chat=lambda system, prompt: reply)
    r = service.draft("A-15")
    service.close()
    assert r["wording"] == wording
    assert r["controls"] == ["Account", "Security", "Suspend service"]
    assert (r["steps"] == GOOD) == (wording != "written by a template")


def test_the_evaluation_can_include_the_model(capsys):
    asked = []
    with_model = evaluate(lambda system, prompt: asked.append(system) or "NONE")
    assert asked and set(asked) == {PICK} and with_model["rows"] == evaluate()["rows"]
    assert main(["eval", "--with-model"]) == 2 and "MODEL_GATEWAY_URL" in capsys.readouterr().err


def test_a_model_that_is_down_changes_nothing(tmp_path):
    def down(system, prompt):
        raise OSError("timed out")
    service = Service(tmp_path, chat=down)
    assert service.ask("how do I pay a bill now", "8.4.0").evidence.answer == "A-02"
    assert service.draft("A-15")["wording"] == "written by a template"
    service.close()


def test_a_pick_outside_the_five_is_ignored(tmp_path):
    five = [("A-01", "x"), ("A-02", "y")]
    assert pick(lambda s, p: "A-02.", "q", five) == "A-02"
    assert pick(lambda s, p: "A-24", "q", five) is None
    service = Service(tmp_path, chat=lambda s, p: "A-77" if s == PICK else "[]")
    r = service.ask("how do I pay a bill now", "8.4.0")
    service.close()
    assert r.evidence.answer == "A-02" and r.picked_by == "text search"
