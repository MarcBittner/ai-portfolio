from datetime import date

import pytest

from linefinder.rules import DEFAULTS, SCREENING_DAY, decide
from linefinder.when import resolve


def patient(*lines, born="1965-03-01"):
    base = {
        "dx": {"date": "2026-11-01", "kind": "Condition", "code": "t2d"},
        "hba1c": {"date": "2026-11-01", "kind": "Observation", "code": "hba1c", "value": 8.0, "unit": "%"},
        "ldl": {"date": "2026-11-01", "kind": "Observation", "code": "ldl", "value": 100, "unit": "mg/dL"},
        "egfr": {"date": "2026-11-01", "kind": "Observation", "code": "egfr", "value": 70, "unit": "mL/min/1.73m2"},
        "bmi": {"date": "2026-11-01", "kind": "Observation", "code": "bmi", "value": 31, "unit": "kg/m2"},
        "glp1": {"date": "2026-11-01", "kind": "MedicationStatement", "drug": "glp1", "status": "never"},
        "mi": {"date": "2026-11-01", "kind": "Condition", "code": "mi", "refuted": True},
    }
    extra = []
    for key, value in lines:
        if key in base:
            base[key] = value
        else:
            extra.append(value)
    rows = [x for x in base.values() if x] + extra
    return {"id": "T", "sex": "F", "born": born, "lines": [{"n": n, **x} for n, x in enumerate(rows, 1)]}


def lab(code, value, unit, day="2026-11-01"):
    return (code, {"date": day, "kind": "Observation", "code": code, "value": value, "unit": unit})


def stopped(when):
    return ("glp1", {"date": "2026-11-01", "kind": "MedicationStatement", "drug": "semaglutide",
                     "status": "stopped", "ended": when})


def run(p, readings=None, answers=(), **params):
    out = decide(p, readings or {}, answers, {**DEFAULTS, **params})
    return out["verdict"], {r["id"]: r for r in out["rules"]}


def test_a_full_record_fits_and_every_rule_names_its_line():
    verdict, rules = run(patient())
    assert verdict == "fits"
    assert len(rules) == 8
    assert all(r["lines"] for k, r in rules.items() if k != "age")


def test_a_value_from_last_year_does_not_meet_within_90_days_and_goes_to_a_nurse():
    verdict, rules = run(patient(lab("hba1c", 8.0, "%", "2025-11-01")))
    assert verdict == "nurse"
    assert rules["hba1c"]["status"] == "ask"
    assert "2025-11-01" not in rules["hba1c"]["why"] and "1 Nov 2025" in rules["hba1c"]["why"]
    assert run(patient(lab("hba1c", 8.0, "%", "2025-11-01")), hba1c_days=500)[0] == "fits"


@pytest.mark.parametrize("day,verdict", [("2026-10-06", "fits"), ("2026-10-05", "nurse")])
def test_the_90th_day_counts_and_the_91st_does_not(day, verdict):
    assert run(patient(lab("hba1c", 8.0, "%", day)))[0] == verdict


@pytest.mark.parametrize("value,unit,verdict", [
    (64, "mmol/mol", "fits"), (52, "mmol/mol", "not_fit"), (98, "mmol/mol", "not_fit"), (8.0, "mg/dL", "nurse")])
def test_hba1c_units_are_converted_and_an_unknown_unit_is_never_guessed(value, unit, verdict):
    assert run(patient(lab("hba1c", value, unit)))[0] == verdict


@pytest.mark.parametrize("value,verdict", [(2.6, "fits"), (1.5, "not_fit")])
def test_ldl_in_mmol_per_litre_is_compared_in_mg_per_dl(value, verdict):
    assert run(patient(lab("ldl", value, "mmol/L")))[0] == verdict


def test_silence_is_never_a_no():
    for key in ("dx", "hba1c", "ldl", "egfr", "bmi", "glp1", "mi"):
        verdict, _ = run(patient((key, None)))
        assert verdict == "nurse", key


def test_a_failed_rule_beats_a_missing_one():
    assert run(patient(("glp1", None), born="1940-01-01"))[0] == "not_fit"


@pytest.mark.parametrize("words,low,high", [
    ("in spring", date(2026, 3, 1), date(2026, 5, 31)),
    ("over the summer", date(2026, 6, 1), date(2026, 8, 31)),
    ("in August", date(2026, 8, 1), date(2026, 8, 31)),
    ("last January", date(2026, 1, 1), date(2026, 1, 31)),
    ("last month", date(2026, 10, 1), date(2026, 10, 31)),
    ("in 2019", date(2019, 1, 1), date(2019, 12, 31)),
])
def test_vague_words_become_a_range_of_days(words, low, high):
    assert resolve(words, date(2026, 11, 5)) == (low, high)


@pytest.mark.parametrize("words", [None, "a while back", "some years ago"])
def test_words_with_no_date_stay_without_one(words):
    assert resolve(words, date(2026, 11, 5)) is None


def test_a_stop_that_straddles_the_line_goes_to_a_nurse():
    assert SCREENING_DAY == date(2027, 1, 4)
    assert run(patient(stopped("2026-07")))[0] == "nurse"
    assert run(patient(stopped("2026-07")), glp1_months=5)[0] == "fits"
    assert run(patient(stopped("2026-07")), glp1_months=9)[0] == "not_fit"


def note(text, day="2026-11-01"):
    return ("note", {"date": day, "kind": "Note", "text": text})


def reading(text, day="2026-11-01", **fact):
    from linefinder.reader import key
    return {key(day, text): [{"quote": text, "when": None, **fact}]}


def test_a_note_in_use_against_a_newer_never_line_is_a_conflict():
    text = "Uses a weekly Ozempic shot."
    p = patient(note(text, "2026-10-01"))
    verdict, rules = run(p, reading(text, "2026-10-01", topic="glp1", says="takes"))
    assert verdict == "nurse" and "disagree" in rules["glp1"]["why"]


def test_a_newer_number_in_a_note_that_would_change_the_answer_goes_to_a_nurse():
    text = "A1c was 11.2 last week."
    p = patient(note(text, "2026-12-01"))
    assert run(p, reading(text, "2026-12-01", topic="lab", says="hba1c", value=11.2))[0] == "nurse"


def test_a_nurse_answer_is_a_new_dated_line_and_moves_the_person():
    p = patient(("glp1", None))
    verdict, rules = run(p, answers=[{"patient": "T", "rule": "glp1", "choice": "never"}])
    assert verdict == "fits" and rules["glp1"]["lines"] == [len(p["lines"]) + 1]
    assert run(p, answers=[{"patient": "T", "rule": "glp1", "choice": "takes"}])[0] == "not_fit"
    p = patient(("hba1c", None))
    assert run(p, answers=[{"patient": "T", "rule": "hba1c", "choice": "value", "value": 64,
                            "unit": "mmol/mol"}])[0] == "fits"
