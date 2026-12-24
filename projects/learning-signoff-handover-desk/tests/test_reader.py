import json
from http.client import IncompleteRead

import pytest

from signoffdesk import practice, reader
from signoffdesk.criteria import CRITERIA, STAGES

DOC = practice.BASE


def found(text, stage):
    return {f.criterion for f in reader.check(text, stage).findings}


@pytest.mark.parametrize("stage", STAGES)
def test_the_sound_piece_has_no_findings_and_nothing_left_unchecked(stage):
    r = reader.check(DOC, stage)
    assert r.findings == [] and r.not_checked == []


@pytest.mark.parametrize("stage", STAGES)
def test_every_planted_pair_is_found_and_nothing_else(stage):
    keys = [k for k, c in CRITERIA.items() if stage in c.stages]
    for a in keys:
        for b in keys:
            if a != b:
                assert found(practice.plant([a, b]), stage) == {a, b}, (stage, a, b)


def test_practice_piece_aims_at_what_the_lead_missed():
    p = practice.build("design", {"level": 2, "verb": 1})
    assert p.key[0] == "level" and len(p.key) == 2
    assert found(p.text, "design") == set(p.key)
    assert len(practice.build("analysis", {}).key) == 2


def test_multiple_choice_is_fine_for_recall_and_for_scenarios_but_not_for_doing():
    base = "Objectives:\nO1. {}\nAssessment:\nA1 (O1) {}\n"
    assert "level" in found(base.format("Isolate the machine", "Multiple-choice question on the steps"), "evaluation")
    assert "level" not in found(base.format("List the steps", "Multiple-choice question on the steps"), "evaluation")
    assert "level" not in found(base.format("Choose the right escalation", "Scenario with four choices"), "evaluation")


def test_an_objective_tested_once_by_doing_is_not_flagged_for_an_extra_quiz():
    text = "Objectives:\nO1. Isolate the machine\nAssessment:\nA1 (O1) Quiz\nA2 (O1) Observed run on the line\n"
    assert "level" not in found(text, "evaluation")


def test_markdown_and_other_labels_are_understood():
    text = "## Learning objectives\n- **LO1:** Isolate the machine\n## Assessments\n* A1 (LO1): Observed run\n"
    assert not {"tested", "level"} & found(text, "evaluation")


def test_cause_that_training_cannot_fix_is_flagged_and_unclear_causes_are_left_to_the_reader():
    assert "cause" in found("Root cause: Staff are paid on volume, so they skip the check.", "analysis")
    assert "cause" not in found("Root cause: Staff do not know how to run the check.", "analysis")
    r = reader.check("Root cause: Something about the morning shift.", "analysis")
    assert "cause" in {n.criterion for n in r.not_checked}


def test_free_text_is_reported_as_not_checked_never_as_passed():
    r = reader.check("We made a lovely course about safety.", "design")
    assert {"tested", "level", "gap", "practice"} <= {n.criterion for n in r.not_checked}


def test_quotes_are_really_in_the_document():
    text = practice.plant(["source", "confidential"])
    for f in reader.check(text, "design").findings:
        assert f.quote in text


# The model. Code decides what it may add.

def reply(*items):
    return lambda *a: (json.dumps({"findings": list(items)}), "test model")


def item(criterion, quote, why="Because."):
    return {"criterion": criterion, "quote": quote, "why": why}



def test_a_model_finding_with_a_real_quote_is_added_to_the_rules():
    line = next(x for x in DOC.splitlines() if x.startswith("Root cause"))
    r = reader.read(DOC, "analysis", chat=reply(item("cause", line[12:60])))
    assert r.source == "model" and r.label == "test model"
    assert [(f.criterion, f.by) for f in r.findings] == [("cause", "model")]


def test_invented_quote_unknown_criterion_and_miscounting_are_discarded_with_a_reason():
    line = next(x for x in DOC.splitlines() if x.startswith("O1"))
    r = reader.read(DOC, "design", chat=reply(
        item("gap", "This sentence is not in the document"), item("tone", line), item("tested", line)))
    assert r.findings == [] and len(r.discarded) == 3
    reasons = " ".join(d.reason for d in r.discarded)
    assert "not in the document" in reasons and "not part of the standard" in reasons and "counted" in reasons


def test_a_model_cannot_remove_what_the_rules_found():
    text = practice.plant(["tested", "confidential"])
    r = reader.read(text, "design", chat=reply())
    assert {f.criterion for f in r.findings} == {"tested", "confidential"}


@pytest.mark.parametrize("answer", ["not json", "[]", '{"findings": 3}', '{"findings": [1, {"criterion": []}]}', "null"])
def test_bad_model_answers_never_break_the_read(answer):
    r = reader.read(practice.plant(["tested", "source"]), "design", chat=lambda *a: (answer, "m"))
    assert {f.criterion for f in r.findings} == {"tested", "source"}


@pytest.mark.parametrize("error", [OSError("refused"), IncompleteRead(b""), TimeoutError()])
def test_model_down_gives_the_rules_and_says_so(error):
    def down(*a):
        raise error

    r = reader.read(practice.plant(["tested", "source"]), "design", chat=down)
    assert r.source == "rules" and "did not answer" in r.label and len(r.findings) == 2
