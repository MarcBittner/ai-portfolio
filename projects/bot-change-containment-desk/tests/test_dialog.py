import pytest
from conftest import GUIA, case

from botdesk.dialog import talk
from botdesk.nlu import Classifier
from botdesk.simulate import simulate


def kinds(design, *messages):
    return [s["kind"] for s in talk(design, messages)]


def test_same_words_score_one_and_strangers_score_zero(design):
    top = Classifier(design).rank("¿DÓNDE está mi paquete?")[0]
    assert (top["intent"], round(top["score"], 3)) == ("rastrear", 1.0)
    assert Classifier(design).rank("zzz")[0]["score"] == 0


def test_collects_the_tracking_number_then_answers_with_it(design):
    steps = talk(design, ["donde esta mi paquete", "es la 4829 1337 0215"])
    assert [s["kind"] for s in steps] == ["ask_slot", "answer"]
    assert GUIA in steps[1]["reply"]


def test_number_in_the_first_message_is_not_asked_again(design):
    assert kinds(design, f"donde esta mi paquete {GUIA}") == ["answer"]


def test_wrong_length_says_how_many_digits_then_hands_off(design):
    steps = talk(design, ["donde esta mi paquete", "48291337021", "no la tengo"])
    assert "11" in steps[1]["reply"] and steps[1]["kind"] == "slot_retry"
    assert steps[2]["kind"] == "handoff"


@pytest.mark.parametrize("said", ["no lo tengo", "No tengo ese dato", "no encuentro la guía", "no sé cuál es el número"])
def test_customer_without_the_number_is_not_asked_again(design, said):
    # Even a bot that accepts almost anything must not read "I do not have it" as a new topic.
    design.threshold = 0.05
    steps = talk(design, ["donde esta mi paquete", said])
    assert steps[-1]["kind"] == "handoff" and "no tiene" in steps[-1]["why"]


def test_a_sentence_that_only_starts_like_a_refusal_is_not_one(design):
    assert kinds(design, "donde esta mi paquete", "no se mueve") == ["ask_slot", "slot_retry"]


def test_not_understood_hands_off_after_the_allowed_attempts(design):
    assert kinds(design, "zzz", "yyy") == ["fallback", "handoff"]


def test_alert_word_wins_over_everything_and_goes_to_its_queue(design):
    step = talk(design, ["donde esta mi paquete, voy a ir a PROFECO"])[0]
    assert (step["kind"], step["queue"]) == ("handoff", "Casos sensibles")


def test_two_close_topics_are_asked_not_guessed(design):
    design.intents[1].phrases = ["dónde está mi paquete perdido"]
    design.intents[0].phrases = ["dónde está mi paquete nuevo"]
    steps = talk(design, ["donde esta mi paquete", "la segunda"])
    assert steps[0]["kind"] == "clarify"
    assert steps[1]["intent"] == steps[0]["options"][1]


def test_same_question_after_the_answer_hands_off(design):
    assert kinds(design, f"rastrear mi envio {GUIA}", "rastrear mi envio") == ["answer", "handoff"]


def test_digression_while_a_number_is_awaited(design):
    steps = talk(design, ["donde esta mi paquete", "cobraron kilos extra", GUIA])
    assert steps[1]["intent"] == "sobrepeso" and steps[2]["queue"] == "Facturación"


def test_a_wrong_answer_is_named_even_if_the_customer_kept_trying(design):
    lost = case("lost", ["donde esta mi paquete", "zzz"], "sobrepeso", "human", "Facturación")
    reason = simulate(design, lost)["reason"]
    assert "contestó «Rastrear envío»" in reason and "se fue" in reason


def test_grades(design, cases):
    assert [simulate(design, c)["grade"] for c in cases] == ["ok_bot", "ok_human", "ok_human"]
    # Published bot asks for a new wording once; a customer with nothing more to say walks away.
    assert simulate(design, case("quits", ["zzz"], "rastrear", "bot"))["grade"] == "false_containment"
    # The bot answers tracking although the customer needed a person.
    wrong = case("wrong", ["donde esta mi paquete"], "sobrepeso", "human", "Facturación")
    assert simulate(design, wrong)["grade"] == "false_containment"
    late = case("late", ["zzz", "me cobraron kilos extra"], "sobrepeso", "human", "Facturación", max_turns=2)
    assert simulate(design, late)["grade"] == "late"
    queue = case("queue", ["cobraron kilos extra"], "sobrepeso", "human", "Reclamos")
    assert simulate(design, queue)["grade"] == "wrong_queue"
    needless = case("needless", ["rastrear mi envio"], "rastrear", "bot", data={})
    assert simulate(design, needless)["grade"] == "needless_transfer"
