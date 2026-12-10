from well_visit import evals, note, rules
from well_visit.data import CHARTS

LEO = next(c for c in CHARTS if c["id"] == "p2")


def test_rules_match_hand_labels():
    assert evals.passed(), evals.report()


def test_minimum_interval_holds_a_dose():
    assert rules.vaccines(49, {"Varicella": [47]})[-1]["status"] == "wait"


def test_growth_needs_two_lines():
    assert rules.growth_flag([[6, 55], [9, 40]]) is None
    assert rules.growth_flag([[6, 55], [9, 20]])


def test_template_passes_its_own_check():
    for chart in CHARTS:
        facts = rules.prepare(chart)
        assert note.check(note.template(chart["name"], facts), facts) == []


def test_check_refuses_past_tense_and_dose_numbers():
    problems = " | ".join(note.check("Leo got his first HepB shot today.", rules.prepare(LEO)))
    assert "numbers a dose" in problems and "already happened" in problems


def test_check_refuses_wrong_vaccine_dose_and_diagnosis():
    facts = rules.prepare(LEO)
    text = note.template("Leo", facts) + " MMR too. Give 5 ml. Your child has reflux."
    problems = " | ".join(note.check(text, facts))
    assert "MMR" in problems and "dose" in problems and "diagnosis" in problems
