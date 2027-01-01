import pytest

from pickup import guard
from pickup.calls import BY_NUMBER, CALLS, Call, hold, menu, person, ring, voicemail
from pickup.chart import CHART, Machine, parse
from pickup.compare import run_all
from pickup.replay import LISTEN_CHOICES, replay


def call(*parts, clinic="Testfield Clinic"):
    return Call(0, clinic, "test", "", parts)


def test_same_call_and_setting_give_the_same_result():
    assert replay(BY_NUMBER[2], 1.5) == replay(BY_NUMBER[2], 1.5)


def test_menu_waits_for_a_key_and_then_moves_on():
    r = replay(call(ring(), menu("For medical records, press 3."), person("Records, this is Ann.", 4.0)), 1.5)
    assert r["actions"][0]["did"] == "pressed 3"
    assert r["reached"]


def test_a_person_hangs_up_after_too_long_a_silence():
    r = replay(call(ring(), person("Desk.", 1.0)), 4.0)
    assert not r["reached"]
    assert "hung up" in r["wrong_turn"]["text"]


def test_a_voice_over_hold_music_is_not_a_person():
    r = replay(call(ring(), hold(12, (2.0, "Please stay on the line.")), person("Records, this is Ann.", 4.0)), 1.5)
    assert r["stretches"][0]["taken"] == "hold"
    assert r["reached"]


def test_the_first_wrong_turn_is_reported_not_the_last():
    r = replay(BY_NUMBER[1], 0.5)
    wrong = [d for d in r["decisions"] if d["kind"] != d["truth"]]
    assert wrong and r["wrong_turn"]["at"] == wrong[0]["at"]


def test_a_mailbox_message_goes_after_the_beep():
    r = replay(call(ring(), voicemail("Please leave a message after the tone.")), 2.0)
    assert r["outcome"] == "message_left"


@pytest.mark.parametrize("listen", LISTEN_CHOICES)
def test_patient_details_are_only_ever_said_to_a_person(listen):
    for c in CALLS:
        for a in replay(c, listen)["actions"]:
            if guard.patient_details_in(a.get("sentence", "")):
                assert a["truth"] == "person", (c.number, a)
                assert a["state"] == "request_records"


def test_every_call_ends():
    for c in CALLS:
        for listen in (0.5, 4.0):
            assert replay(c, listen)["outcome"] in ("reached", "message_left", "failed")


# ---- the sentence guard

@pytest.mark.parametrize("sentence", [
    "I am calling about Rowan Ellery.",
    "The date of birth is March 14, 1962.",
    "Born 14 March 1962.",
    "DOB 03/14/1962.",
    "It is for ELLERY.",
])
def test_name_or_birth_date_is_refused_before_a_person_says_they_are_the_clinic(sentence):
    assert not guard.allowed(sentence, "confirm_clinic", person_confirmed=False)


def test_name_and_birth_date_are_refused_on_a_voicemail_even_after_a_yes():
    assert not guard.allowed("Calling about Rowan Ellery.", "leave_message", person_confirmed=True)


def test_name_and_birth_date_pass_once_confirmed():
    assert guard.allowed("For Rowan Ellery, born March 14, 1962.", "request_records", person_confirmed=True)


def test_a_refused_model_sentence_is_replaced_by_the_rule_sentence():
    bad = {"leave_message": "Please call about Rowan Ellery."}
    text, source = guard.sentence("leave_message", "Testfield Clinic", False, recorded=bad)
    assert "Rowan" not in text and source == "rule"


# ---- the chart

def test_a_step_that_is_not_in_the_file_cannot_be_taken():
    m = Machine(CHART)
    assert not m.fire("heard.yes")
    assert m.state == "listening"


def test_removing_a_transition_from_the_file_removes_the_step():
    xml = CHART.source.replace('<transition event="heard.option" target="press_key"/>', "")
    assert xml != CHART.source
    m = Machine(parse(xml))
    assert m.fire("heard.menu")
    assert not m.fire("heard.option") and m.state == "menu"


def test_the_records_can_only_be_asked_for_after_a_yes():
    into = {(s, e) for s, e, t in CHART.edges() if t == "request_records" and s != t}
    assert into == {("confirm_clinic", "heard.yes")}


def test_listening_longer_costs_the_person_silence():
    silence = run_all(4.0)["silence"]
    assert silence["now"]["average"] > silence["start"]["average"] + 1
    assert silence["now"]["hellos"] > silence["start"]["hellos"]


def test_a_failed_call_says_why_the_person_was_left_in_silence():
    result = replay(BY_NUMBER[36], 1.5)
    assert "never asked them" in result["why"]
