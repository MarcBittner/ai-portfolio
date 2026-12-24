import json

import pytest

from causedesk import notes, reply, sample
from causedesk.engine import Request, assess

NOTES = """Director: Everyone needs a refresher course.
Agent, 3 years: I know the policy by heart. The old screen does not show the limit.
Lead: Some of them don't know how to say no."""


def said(*items):
    return lambda *_: (json.dumps({"evidence": list(items)}), "m")


def item(quote, cause="tool", direction="for"):
    return {"quote": quote, "cause": cause, "direction": direction}


def test_rules_split_causes_from_requests_for_training():
    found, asks = notes.by_rules(NOTES)
    assert asks == ["Everyone needs a refresher course."]
    assert [(e.cause, e.direction, e.speaker, e.own_work) for e in found] == [
        ("skill", "against", "Agent, 3 years", True), ("tool", "for", "Agent, 3 years", False),
        ("skill", "for", "Lead", False)]


@pytest.mark.parametrize("line, asks, causes", [
    ("We should not build another course, the screen is slow.", 0, ["tool"]),
    ("Fix the old screen, not another training.", 0, ["tool"]),
    ("They do not get enough training, please run a workshop.", 1, [])])
def test_a_sentence_against_training_is_not_read_as_asking_for_it(line, asks, causes):
    found, asked = notes.by_rules(f"Lead: {line}")
    assert (len(asked), [e.cause for e in found]) == (asks, causes)


@pytest.mark.parametrize("bad, why", [
    (item("The scanner breaks every single day."), "Nobody"),
    (item("Everyone needs a refresher course.", "skill"), "asks for training"),
    (item("The old screen does not show the limit.", "attitude"), "not one"),
    (item("the limit"), "too short"), ("nonsense", "No quote")])
def test_model_evidence_that_fails_a_check_is_refused_with_the_reason(bad, why):
    r = notes.read(NOTES, chat=said(bad))
    assert why in r.refused[0]["why"] and all(e.source == "rules" for e in r.evidence)


def test_model_can_add_but_a_reading_that_clashes_with_the_rules_starts_dropped():
    text = NOTES + "\nAgent, new: Customers shout and I give in."
    r = notes.read(text, chat=said(item("Customers shout and I give in.", "skill"),
                                   item("I know the policy by heart.", "skill", "for")))
    added = [e for e in r.evidence if e.source == "model"]
    assert [(e.speaker, e.keep) for e in added] == [("Agent, new", True), ("Agent, 3 years", False)]


@pytest.mark.parametrize("answer", ["", "no json", '{"evidence": 5}', "[1]", '{"other": []}'])
def test_unusable_model_answer_falls_back_and_says_so(answer):
    r = notes.read(NOTES, chat=lambda *_: (answer, "m"))
    assert not r.used_model and "did not give" in r.reader and len(r.evidence) == 3


def refunds():
    req = Request(**sample.build()["requests"][0])
    return req, assess(req)


def test_reply_that_keeps_the_facts_is_used():
    req, a = refunds()
    good = f"Thank you for raising this. {a.headline} We will not build the course, and I will come back to you."
    assert reply.write(req, a, chat=lambda *_: (good, "m")).text == good


@pytest.mark.parametrize("tail, why", [
    ("It will lift the rate by 37 points.", "37"), ("It will double the rate.", "double"),
    ("We will also start to design the course next month.", "promised a course")])
def test_reply_that_invents_or_promises_is_thrown_away(tail, why):
    req, a = refunds()
    r = reply.write(req, a, chat=lambda *_: (f"{a.headline} {tail}", "m"))
    assert why in r.check and a.headline in r.text and tail not in r.text and "template" in r.writer


def test_reply_that_leaves_the_decision_out_or_a_dead_model():
    req, a = refunds()
    assert "word for word" in reply.write(req, a, chat=lambda *_: ("Great idea, thanks!", "m")).check

    def down(*_):
        raise OSError("down")

    assert "did not answer" in reply.write(req, a, chat=down).writer


def test_every_sample_template_passes_the_same_check():
    for raw in sample.build()["requests"]:
        req = Request(**raw)
        a = assess(req)
        text = reply.template(req, a)
        assert reply.problem(text, text, a) == ""
