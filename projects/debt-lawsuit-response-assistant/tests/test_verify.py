from datetime import date

from suitresponse.analysis import analyse
from suitresponse.extract import extract
from suitresponse.verify import BAD_MODEL_OUTPUT, check_narration


def analysis(text):
    return analyse(extract(text), date(2026, 12, 7))


def test_faithful_narration_passes(clean):
    a = analysis(clean)
    text = "The claim is $3,418.62 and your answer is due January 4, 2027, 28 days from today. See [D-SOL] and [D-STANDING]."
    r = check_narration(text, a)
    assert not r["overridden"] and r["drift"] == [] and r["dropped_ids"] == [] and r["text"] == text


def test_wrong_amount_is_overridden_with_code_text(clean):
    a = analysis(clean)
    r = check_narration("You owe $4,300.00.", a)
    assert r["overridden"] and r["drift"][0]["kind"] == "amount" and r["drift"][0]["computed"] == "$3,418.62"
    assert r["text"] == a["template_narration"]


def test_wrong_date_and_days(clean):
    a = analysis(clean)
    assert check_narration("Due March 3, 2027.", a)["drift"][0]["kind"] == "date"
    assert check_narration("You have 12 days.", a)["drift"][0]["kind"] == "days"


def test_hallucinated_id_is_dropped_and_shown(clean):
    a = analysis(clean)
    r = check_narration("Defences [D-SOL] and [D-ESTOPPEL-9] apply.", a)
    assert r["dropped_ids"] == ["D-ESTOPPEL-9"] and "ESTOPPEL" not in r["text"] and "[D-SOL]" in r["text"]


def test_defence_that_does_not_apply_is_dropped(clean):
    a = analysis(clean)
    assert check_narration("Also [D-VENUE].", a)["dropped_ids"] == ["D-VENUE"]


def test_scripted_bad_output_is_fully_caught(clean):
    r = check_narration(BAD_MODEL_OUTPUT, analysis(clean))
    assert r["overridden"] and "D-ESTOPPEL-9" in r["dropped_ids"]
    assert {d["kind"] for d in r["drift"]} == {"amount", "date", "days"}
