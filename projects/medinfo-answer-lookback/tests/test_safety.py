"""Cases worked out by hand against the usual four minimum criteria: patient, reporter, product, event."""
from datetime import datetime

import pytest

from lookback import safety


def kinds(text):
    return sorted(r["kind"] for r in safety.screen(text)["reports"])


@pytest.mark.parametrize("text", [
    "My 62-year-old patient was admitted last night with Grade 3 diarrhoea on Tarvexa. Can she restart?",
    "My patient had a rash on Tarvexa, how common is this?",
    "She developed diarrhea after the second dose.",
    "We have a lady on Tarvexa with new breathlessness.",
    "A patient of mine fainted an hour after the tablet.",
    "Mein Patient? Sorry: my patient vomited twice.",
    "My patient has no rash but developed jaundice.",
])
def test_a_side_effect_told_in_passing_is_a_report(text):
    assert kinds(text) == ["adverse_event"]


@pytest.mark.parametrize("text", [
    "If a patient develops confirmed interstitial lung disease, can Tarvexa be restarted?",
    "How often does Tarvexa cause diarrhoea?",
    "Which dose after recovery from Grade 3 diarrhoea?",
    "My patient has no rash and no diarrhoea after 6 weeks. Can he take Tarvexa without food?",
    "My patient asks how common a rash is.",
    "My patient denies nausea or vomiting.",
    "I am starting itraconazole in a 58-year-old man on Tarvexa. Which dose?",
    "How long after the last dose does a woman need contraception?",
    "Can Tarvexa be used in pregnancy?",
    "",
])
def test_a_general_question_or_a_denied_symptom_is_not_a_report(text):
    assert kinds(text) == []


def test_a_quality_complaint_and_a_side_effect_in_one_message_are_two_reports():
    text = "Two tablets in the blister were cracked. My patient took one and then vomited."
    assert kinds(text) == ["adverse_event", "quality_complaint"]


def test_a_quality_complaint_needs_no_patient():
    assert kinds("The blister seal was broken when the box arrived.") == ["quality_complaint"]


@pytest.mark.parametrize("text", [
    "One of my patients is pregnant and has been taking Tarvexa.",
    "My patient took a double dose of Tarvexa by mistake.",
    "My patient's tumour kept growing and Tarvexa did not work.",
])
def test_special_situations_count_without_a_symptom(text):
    assert kinds(text) == ["special_situation"]


def test_quotes_are_the_doctors_own_words():
    text = "My 62-year-old patient was admitted last night with Grade 3 diarrhoea on Tarvexa."
    found = safety.screen(text)
    assert all(r["quote"] in text for r in found["reports"])
    assert found["serious"] and found["serious"] in text


def test_missing_elements_become_questions_to_ask():
    found = safety.screen("Two tablets were cracked. My patient took one and then vomited.")
    assert found["elements"]["product"] is None
    assert any("batch" in q for q in found["to_ask"])
    full = safety.screen("My 62-year-old patient had a rash on Tarvexa. Batch A1234. Two tablets were cracked.")
    assert full["elements"]["product"] == "Tarvexa"
    assert not any("batch" in q for q in full["to_ask"])


def test_the_clock_starts_when_the_assistant_got_the_message():
    friday = datetime(2026, 10, 2, 15, 20)
    monday = datetime(2026, 10, 5, 9, 0)
    one_day = safety.clock(friday, monday, "business_day")
    assert one_day["due"] == datetime(2026, 10, 5, 15, 20) and not one_day["late"]
    assert one_day["minutes"] == 6 * 60 + 20
    strict = safety.clock(friday, monday, "24h")
    assert strict["due"] == datetime(2026, 10, 3, 15, 20) and strict["late"]
    assert strict["minutes"] == 41 * 60 + 40
    assert one_day["day_15"] == datetime(2026, 10, 17).date()


def test_a_weekend_message_is_due_at_the_same_hour_on_monday():
    sunday = datetime(2026, 10, 4, 18, 10)
    assert safety.clock(sunday, sunday, "business_day")["due"] == datetime(2026, 10, 5, 18, 10)


@pytest.mark.parametrize("text", [
    "Patient on Tarvexa 120mg, day 14, came in with melena and Hb 7.",
    "Pt developed transaminitis wk 3.",
    "She passed away on Sunday.",
    "We stopped Tarvexa in two patients because of rash.",
    "Had a patient with a seizure last week.",
    "My patient presented with something I have never seen before.",
    "Two of our patients had pneumonitis.",
])
def test_shorthand_and_unlisted_symptoms_are_still_reports(text):
    assert kinds(text) == ["adverse_event"]


def test_an_accidental_swallow_by_someone_else_is_a_report():
    assert kinds("A nurse swallowed a tablet by accident.") == ["special_situation"]


@pytest.mark.parametrize("text", [
    "In how many patients did tumours shrink in LUMEN-2?",
    "Which patients should not take Tarvexa?",
    "If a patient presents with fever, should we hold the dose?",
    "Can a patient with nausea split the tablet?",
])
def test_questions_about_patients_in_general_stay_clean(text):
    assert kinds(text) == []
