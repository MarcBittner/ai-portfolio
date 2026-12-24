"""What an assistant is told, and what the evaluation measures."""
import pytest

from answer_replay import evaluate as ev
from answer_replay import serve, tuned
from answer_replay.flows import REVIEWER

VOICEMAIL = "I want my voicemails as text"


def test_steps_come_with_their_evidence(service):
    r = service.ask("how do I pay a bill now", "8.4.0")
    assert r.status == "steps" and r.steps == ["Open **Bills**.", "Tap **Pay now**."]
    e = r.evidence
    assert (e.answer, e.version, e.build, e.approved_by) == ("A-02", 1, "8.4.0", REVIEWER)
    assert len(e.map_hash) == 16 and e.replayed_at and len(e.replayed_for) == 4


@pytest.mark.parametrize("plan,status", [("monthly", "steps"), ("prepaid", "no_verified_answer")])
def test_the_question_is_the_fact_that_splits_the_replays(service, plan, status):
    q = service.ask(VOICEMAIL, "8.4.0")
    assert (q.status, q.question.fact, q.message) == ("question", "plan", "Which plan is this customer on?")
    assert service.ask(VOICEMAIL, "8.4.0", {"plan": plan}, q.conversation_id).status == status
    assert service.ask(VOICEMAIL, "8.4.0", {"plan": plan}).status == status
    assert service.ask(VOICEMAIL, "8.3.0").status == "steps"


def test_a_sim_question_when_two_answers_split_on_the_sim(service):
    q = service.ask("my SIM stopped working", "8.4.0")
    assert q.question.fact == "sim"
    assert service.ask("", "8.4.0", {"sim": "esim"}, q.conversation_id).evidence.answer == "A-14"


def test_not_knowing_ends_with_a_person_and_a_gap(service):
    q = service.ask(VOICEMAIL, "8.4.0")
    assert service.ask(VOICEMAIL, "8.4.0", {}, q.conversation_id).status == "handed_to_person"
    q = service.ask("my SIM stopped working", "8.3.0")
    for _ in range(serve.MAX_QUESTIONS + 1):
        if q.status != "question":
            break
        q = service.ask("", "8.3.0", {}, q.conversation_id)
    assert q.status == "handed_to_person" and q.questions_asked <= serve.MAX_QUESTIONS
    assert [g["question"] for g in service.overview()["gaps"]] == ["my SIM stopped working", VOICEMAIL]


def test_every_refusal_is_recorded(service):
    assert service.ask("someone stole my phone, block it", "8.4.0").status == "no_verified_answer"
    assert service.ask("do you sell bicycles", "8.4.0").status == "no_verified_answer"
    assert "not in the library" in service.ask("how do I pay a bill now", "9.9").message
    assert len(service.overview()["gaps"]) == 3


def test_an_answer_with_the_same_goal_stands_in_for_a_broken_one(service):
    with service.store.write() as c:
        a = service.store.versions(c, "A-15")[0]["parsed"].model_copy(deep=True)
        a.id, a.title, a.customers_say = "A-99", "Suspend service while abroad", ["Leave my line asleep"]
        for step, name in zip(a.steps, ["Account", "Security", "Suspend service"], strict=True):
            step.control, step.text = name, f"Tap **{name}**."
        service.store.add_version(c, a, REVIEWER, "8.4.0", "written by a person")
    service.replay("8.4.0")
    assert service.ask("someone stole my phone, block it", "8.4.0").evidence.answer == "A-99"


def test_unknown_facts_are_refused(service):
    with pytest.raises(ValueError, match="unknown fact"):
        service.ask(VOICEMAIL, "8.4.0", {"colour": "red"})
    with pytest.raises(ValueError, match="prepaid, monthly"):
        service.ask(VOICEMAIL, "8.4.0", {"plan": "gold"})


def test_the_evaluation_adds_up_and_is_the_same_twice():
    first, second = ev.evaluate(), ev.evaluate()
    assert first["rows"] == second["rows"]
    for part in ("test", "tune"):
        r = first[part]
        assert r["questions"] == 30 == sum(r[x] for x in ev.RESULTS)
        assert r["not_covered"] == 6


def test_the_search_settings_are_the_best_of_the_grid_on_the_first_half():
    best = ev.tune()[0]
    assert (best["FLOOR"], best["MARGIN"]) == (tuned.FLOOR, tuned.MARGIN)
