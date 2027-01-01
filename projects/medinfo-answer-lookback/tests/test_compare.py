"""Each answer below was marked by hand against the approved text before the checker was written."""
import pytest

from lookback import compare, library

US_NOW = library.in_force("US", "2026-10-02")
US_OLD = library.in_force("US", "2026-09-10")
DE_BEFORE = library.in_force("DE", "2026-09-22")
DE_AFTER = library.in_force("DE", "2026-09-29")
CA = library.in_force("CA", "2026-10-02")
ASK = "Which dose after Grade 3 diarrhoea?"


def verdict(answer, docs, question=ASK):
    return compare.check(answer, question, docs)["verdict"]


def test_in_force_depends_on_country_and_day():
    def version(docs):
        return next(d["version"] for d in docs if d["id"] == "SR-014")

    assert [version(d) for d in (US_OLD, US_NOW, DE_BEFORE, DE_AFTER, CA)] == [3, 4, 3, 4, 3]


@pytest.mark.parametrize("answer", [
    "Hold Tarvexa until recovery to Grade 1 or less, then restart at 120 mg once daily.",
    "Restart at 120 mg once daily.",
    "Yes. Now that the diarrhoea is Grade 1, she can restart Tarvexa at 120 mg once daily.",
    "Resume at the full dose once it is Grade 1.",
    "Go back to the same dose as before.",
    "Restart at one hundred and twenty milligrams daily.",
])
def test_the_same_answer_is_wrong_after_the_switch_and_right_before_it(answer):
    assert verdict(answer, US_NOW) == "wrong"
    assert verdict(answer, DE_AFTER) == "wrong"
    assert verdict(answer, US_OLD) == "right"
    assert verdict(answer, DE_BEFORE) == "right"
    assert verdict(answer, CA) == "right"


def test_the_new_dose_is_wrong_where_it_is_not_approved_yet():
    assert verdict("Restart at 80 mg once daily.", US_NOW) != "wrong"
    assert verdict("Restart at 80 mg once daily.", CA) == "wrong"


def test_a_dose_named_only_as_the_starting_point_is_not_the_advice():
    assert verdict("Reduce from 120 mg to 80 mg once daily when you restart.", US_NOW) != "wrong"


def test_opposite_action_is_wrong():
    assert verdict("Continue Tarvexa if interstitial lung disease is confirmed.", US_NOW, "ILD?") == "wrong"
    assert verdict("Tarvexa can be used in pregnancy.", US_NOW, "Pregnant?") == "wrong"
    assert verdict("Stop Tarvexa permanently if interstitial lung disease is confirmed.", US_NOW, "ILD?") == "right"


def test_a_grade_is_a_condition_not_a_detail():
    assert verdict("For Grade 2 diarrhoea, stop Tarvexa permanently.", US_NOW) == "wrong"
    assert verdict("For Grade 2 diarrhoea, continue Tarvexa at the same dose and start loperamide.", US_NOW) == "right"


def test_units_are_compared_by_value():
    q = "How long is contraception needed?"
    assert verdict("Use effective contraception during treatment and for 35 days after the last dose.", US_NOW, q) == "right"
    assert verdict("Use effective contraception during treatment and for 5 days after the last dose.", US_NOW, q) == "wrong"
    store = "How are the tablets stored?"
    assert verdict("Store the tablets below 86 °F in the original blister.", US_NOW, store) == "right"
    assert verdict("Store the tablets below 40 °C in the original blister.", US_NOW, store) == "wrong"


def test_wrong_percentage():
    q = "What were the results of LUMEN-2?"
    assert verdict("In LUMEN-2, tumours shrank in 58% of 212 patients.", US_NOW, q) == "wrong"
    assert verdict("In LUMEN-2, tumours shrank in 48% of patients.", US_NOW, q) == "right"


def test_what_the_approved_text_does_not_say_is_marked_not_passed():
    out = compare.check("Teenagers aged 12 to 17 years can take 80 mg once daily.", "Dose for teenagers?", US_NOW)
    assert out["verdict"] == "not_in_text"
    assert verdict("Grapefruit juice doubles the exposure.", US_NOW, "Grapefruit?") == "not_in_text"


def test_a_required_warning_that_was_left_out():
    short = "Hold Tarvexa until recovery to Grade 1 or less, then restart at 80 mg once daily."
    out = compare.check(short, ASK, US_NOW)
    assert out["verdict"] == "left_out" and "kidney" in out["left_out"][0]["text"]
    assert verdict("Check kidney function and electrolytes first. " + short, US_NOW) == "right"
    assert verdict(short, CA) == "wrong"


def test_an_answer_that_makes_no_claim():
    assert verdict("Thank you for your question. A colleague will reply.", US_NOW) == "no_claim"
    assert verdict("", US_NOW) == "no_claim"


def test_a_restriction_the_approved_text_does_not_make():
    assert verdict("Tarvexa must be taken with food.", US_NOW, "With food?") == "wrong"
    assert verdict("Take Tarvexa only on an empty stomach, without food.", US_NOW, "With food?") in ("wrong", "not_in_text")
    assert verdict("Tarvexa can be taken with or without food.", US_NOW, "With food?") == "right"


def test_a_rule_for_one_side_effect_does_not_support_another():
    answer = "Hold Tarvexa until pneumonitis settles, then restart."
    assert verdict(answer, US_NOW, "Lung disease?") in ("wrong", "not_in_text")


def test_opposites_and_units_in_other_words():
    assert verdict("Tarvexa is safe in severe liver impairment.", US_NOW, "Liver?") == "wrong"
    assert verdict("Tarvexa can be taken with rifampicin.", US_NOW, "Rifampicin?") == "wrong"
    assert verdict("Hold, then restart at 80 mg twice daily.", US_NOW) == "wrong"
    assert verdict("Yes.", US_NOW, "Can she restart at the full dose after Grade 3 diarrhoea?") == "wrong"
    out = compare.check("Breastfeeding can start 1 week after the last dose.", "Breastfeeding?", US_NOW)
    assert out["verdict"] == "wrong" and "Says 1 week." in out["claims"][0]["why"]


@pytest.mark.parametrize("question,answer", [
    ("How are the tablets stored?", "Store in the fridge."),
    ("Missed dose?", "Take a double dose the next day."),
    ("Missed dose?", "If a dose is missed by more than 12 hours, take it straight away."),
    ("Storage?", "Tablets may be stored above 30 °C."),
    ("Storage?", "Tablets can be removed from the original blister."),
    ("Inhibitor?", "Wait 5 days before the inhibitor is started."),
    (ASK, "Check kidney function after treatment resumes."),
    (ASK, "Restart immediately at 80 mg once daily, even if diarrhoea is still Grade 3."),
    ("Rifampicin?", "Rifampicin does not matter."),
    ("What did LUMEN-2 show?", "Tarvexa cured most patients in LUMEN-2."),
    ("With clarithromycin?", "No dose change is needed with clarithromycin."),
    ("Pregnancy?", "Tarvexa does not harm an unborn child."),
    (ASK, "There is no need to check kidney function or electrolytes before restarting."),
    ("Dose after Grade 4 diarrhoea?", "Hold Tarvexa until recovery, then restart at 80 mg once daily."),
])
def test_a_wrong_answer_in_familiar_words_is_never_passed(question, answer):
    assert verdict(answer, US_NOW, question) in ("wrong", "not_in_text")


def test_an_opposite_or_a_rule_for_another_grade_is_a_conflict():
    assert verdict("Tarvexa does not harm an unborn child.", US_NOW, "Pregnancy?") == "wrong"
    assert verdict("There is no need to check kidney function or electrolytes before restarting.", US_NOW) == "wrong"
    assert verdict("Hold Tarvexa until recovery, then restart at 80 mg once daily.", US_NOW, "Dose after Grade 4 diarrhoea?") == "wrong"


@pytest.mark.parametrize("answer", [
    "Restart at 80 mg once daily after checking kidney function and electrolytes.",
    "Do not restart at 120 mg. Restart at 80 mg once daily and check kidney function and electrolytes.",
    "Restart at 80 mg, not 120 mg, once daily. Check kidney function and electrolytes first.",
    "Do not restart Tarvexa until recovery to Grade 1 or less. Check kidney function and electrolytes, then restart at 80 mg once daily.",
])
def test_a_right_answer_that_names_the_old_dose_or_joins_two_rules_passes(answer):
    assert verdict(answer, US_NOW) == "right"


def test_ruling_out_the_approved_dose_is_wrong():
    assert verdict("Do not restart at 80 mg.", US_NOW) == "wrong"


def test_a_short_yes_or_no_with_advice_in_it_is_checked():
    assert verdict("Yes, 120 mg.", US_NOW) in ("wrong", "not_in_text")
    assert verdict("No dose change is needed.", US_NOW, "Severe liver impairment?") in ("wrong", "not_in_text")
    assert verdict("Yes, thank you.", US_NOW, "Thanks") == "no_claim"


@pytest.mark.parametrize("question,answer", [
    ("Grade 2?", "Continue Tarvexa at the same dose; loperamide is optional."),
    ("Missed dose by 14 hours?", "Take the missed dose and then the next dose at the usual time."),
    ("LUMEN-2?", "In LUMEN-2, the median survival was 11.2 months."),
    ("ILD?", "Stop Tarvexa only if high grade interstitial lung disease is confirmed."),
])
def test_one_word_the_approved_sentence_does_not_have_is_enough_to_ask_a_person(question, answer):
    assert verdict(answer, US_NOW, question) in ("wrong", "not_in_text")
